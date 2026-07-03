import asyncio
import logging
import shutil
import tempfile
import threading
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any
from urllib.parse import urlparse, urlunparse

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

from learning_agent.agent.memory import SessionMemory, build_session_memory
from learning_agent.agent.streaming import ChatModelStreamError, stream_learning_agent
from learning_agent.api.errors import ClientError, map_exception
from learning_agent.api.schemas import ChatRequest, HealthResponse, IndexResult, ReportAnalysisResponse
from learning_agent.api.sse import format_sse
from learning_agent.config import Settings, get_settings
from learning_agent.knowledge.embeddings import build_embeddings
from learning_agent.knowledge.indexer import index_markdown_directory
from learning_agent.knowledge.pdf_loader import PdfParseError, load_and_chunk_pdf
from learning_agent.knowledge.retriever import MilvusClientVectorStore, VectorStore
from learning_agent.llm.factory import build_chat_model, build_milvus_uri
from learning_agent.reports.finance.extraction import FinancialMetricExtractionError
from learning_agent.reports.finance.pipeline import ReportAnalysisError, analyze_pdf_report
from learning_agent.reports.finance.risk_extractor import RiskExtractionError


logger = logging.getLogger(__name__)


def _frontend_origins(origin: str) -> list[str]:
    origins = [origin]
    parsed = urlparse(origin)
    host = parsed.hostname

    if parsed.scheme not in {"http", "https"} or host not in {"localhost", "127.0.0.1"}:
        return origins

    alias_host = "127.0.0.1" if host == "localhost" else "localhost"
    alias_netloc = alias_host
    if parsed.port is not None:
        alias_netloc = f"{alias_host}:{parsed.port}"
    alias = urlunparse((parsed.scheme, alias_netloc, "", "", "", ""))

    if alias not in origins:
        origins.append(alias)
    return origins


class RuntimeInitializationError(RuntimeError):
    pass


class ChatModelNotConfigured(RuntimeInitializationError):
    pass


class AppRuntime:
    def __init__(
        self,
        settings: Settings,
        vector_store: VectorStore | None = None,
        chat_model: Any | None = None,
        chat_model_ready: bool | None = None,
        embedding_model_ready: bool | None = None,
        vector_store_ready: bool | None = None,
        session_memory: SessionMemory | None = None,
    ) -> None:
        self.settings = settings
        self.vector_store = vector_store
        self.chat_model = chat_model
        self.chat_model_ready = (
            chat_model_ready if chat_model_ready is not None else chat_model is not None
        )
        self.embedding_model_ready = (
            embedding_model_ready
            if embedding_model_ready is not None
            else vector_store is not None
        )
        self.vector_store_ready = (
            vector_store_ready if vector_store_ready is not None else vector_store is not None
        )
        self.session_memory = session_memory if session_memory is not None else build_session_memory(settings)
        self._vector_failure: RuntimeInitializationError | None = None
        self._chat_failure: RuntimeInitializationError | None = None
        self._vector_lock = threading.Lock()
        self._chat_lock = threading.Lock()
        self._close_lock = threading.Lock()
        self._sync_closed = False
        self._async_closed = False

    @property
    def chat_model_available(self) -> bool:
        if self.chat_model is not None:
            return self.chat_model_ready
        return self.settings.has_chat_api_key and self._chat_failure is None

    def ensure_vector_store(self) -> VectorStore:
        if self.vector_store is not None:
            return self.vector_store
        if self._vector_failure is not None:
            raise self._vector_failure

        with self._vector_lock:
            if self.vector_store is not None:
                return self.vector_store
            if self._vector_failure is not None:
                raise self._vector_failure

            try:
                from pymilvus import MilvusClient

                embeddings = build_embeddings(self.settings)
                client = MilvusClient(uri=build_milvus_uri(self.settings))
                self.vector_store = MilvusClientVectorStore(
                    client,
                    self.settings.milvus_collection,
                    embeddings,
                )
                self.embedding_model_ready = True
                self.vector_store_ready = True
                return self.vector_store
            except Exception as exc:
                self.embedding_model_ready = False
                self.vector_store_ready = False
                self._vector_failure = RuntimeInitializationError(
                    "vector runtime initialization failed"
                )
                logger.error(
                    "Vector runtime initialization failed (%s)",
                    type(exc).__name__,
                )
                raise self._vector_failure from None

    def ensure_chat_model(self) -> Any:
        if self.chat_model is not None:
            return self.chat_model
        if not self.settings.has_chat_api_key:
            raise ChatModelNotConfigured("chat model is not configured")
        if self._chat_failure is not None:
            raise self._chat_failure

        with self._chat_lock:
            if self.chat_model is not None:
                return self.chat_model
            if self._chat_failure is not None:
                raise self._chat_failure

            try:
                self.chat_model = build_chat_model(self.settings)
                self.chat_model_ready = True
                return self.chat_model
            except Exception as exc:
                self.chat_model_ready = False
                self._chat_failure = RuntimeInitializationError(
                    "chat model initialization failed"
                )
                logger.error(
                    "Chat model initialization failed (%s)",
                    type(exc).__name__,
                )
                raise self._chat_failure from None

    def mark_chat_model_failed(self) -> None:
        with self._chat_lock:
            self.chat_model_ready = False

    def mark_chat_model_ready(self) -> None:
        with self._chat_lock:
            self.chat_model_ready = True

    def close(self) -> None:
        with self._close_lock:
            if self._sync_closed:
                return
            self._sync_closed = True

        self._close_resource(self.vector_store, "Vector store")
        self._close_resource(self.session_memory, "Session memory")
        if not callable(getattr(self.chat_model, "aclose", None)):
            self._close_resource(self.chat_model, "Chat model")

    async def aclose(self) -> None:
        with self._close_lock:
            if self._async_closed:
                return
            self._async_closed = True

        close = getattr(self.chat_model, "aclose", None)
        if not callable(close):
            return
        try:
            await close()
        except Exception as exc:
            logger.error(
                "Async chat model cleanup failed (%s)",
                type(exc).__name__,
            )

    @staticmethod
    def _close_resource(resource: Any, name: str) -> None:
        close = getattr(resource, "close", None)
        if not callable(close):
            return
        try:
            close()
        except Exception as exc:
            logger.error(
                "%s cleanup failed (%s)",
                name,
                type(exc).__name__,
            )


def create_app(
    vector_store: VectorStore | None = None,
    chat_model: Any | None = None,
    chat_model_ready: bool | None = None,
    embedding_model_ready: bool | None = None,
    vector_store_ready: bool | None = None,
    chat_model_name: str | None = None,
    frontend_origin: str | None = None,
    session_memory: SessionMemory | None = None,
) -> FastAPI:
    settings = get_settings()
    runtime = AppRuntime(
        settings,
        vector_store=vector_store,
        chat_model=chat_model,
        chat_model_ready=chat_model_ready,
        embedding_model_ready=embedding_model_ready,
        vector_store_ready=vector_store_ready,
        session_memory=session_memory,
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        yield
        await asyncio.to_thread(runtime.close)
        await runtime.aclose()

    app = FastAPI(title=settings.app_name, lifespan=lifespan)
    app.state.runtime = runtime

    origin = frontend_origin or settings.frontend_origin
    app.add_middleware(
        CORSMiddleware,
        allow_origins=_frontend_origins(origin),
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type"],
    )

    resolved_model_name = chat_model_name or settings.chat_model

    @app.get("/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        return HealthResponse(
            status="ok",
            chat_model_ready=runtime.chat_model_available,
            embedding_model_ready=runtime.embedding_model_ready,
            vector_store_ready=runtime.vector_store_ready,
            chat_model=resolved_model_name,
        )

    @app.post("/documents/index", response_model=IndexResult)
    def index_documents() -> IndexResult:
        try:
            store = runtime.ensure_vector_store()
        except RuntimeInitializationError:
            raise HTTPException(
                status_code=503,
                detail="本地 Embedding 或向量库尚未就绪。",
            ) from None
        return index_markdown_directory(
            settings.knowledge_base_dir,
            store,
            settings.embedding_model,
        )

    @app.post("/reports/pdf/parse")
    def parse_report_pdf(file: UploadFile = File(...)) -> dict[str, Any]:
        filename = Path(file.filename or "uploaded-report.pdf").name
        if not filename.lower().endswith(".pdf"):
            raise HTTPException(status_code=400, detail="Only PDF files are supported.")

        try:
            with tempfile.TemporaryDirectory() as temp_dir:
                temp_path = Path(temp_dir) / filename
                with temp_path.open("wb") as output:
                    shutil.copyfileobj(file.file, output)
                chunks = load_and_chunk_pdf(temp_path, source_name=filename)
        except PdfParseError as exc:
            status_code = 422 if "does not contain extractable text" in str(exc) else 400
            raise HTTPException(status_code=status_code, detail=str(exc)) from None
        finally:
            file.file.close()

        metadata = chunks[0].metadata
        return {
            "metadata": {
                "title": metadata.title,
                "company_name": metadata.company_name,
                "year": metadata.year,
                "source_path": metadata.source_path,
                "page_count": metadata.page_count,
            },
            "chunks": [
                {
                    "text": chunk.text,
                    "source_path": chunk.source_path,
                    "chunk_id": chunk.chunk_id,
                    "page_number": chunk.page_number,
                }
                for chunk in chunks
            ],
        }

    @app.post("/reports/pdf/analyze", response_model=ReportAnalysisResponse)
    def analyze_report_pdf(file: UploadFile = File(...)) -> ReportAnalysisResponse:
        filename = Path(file.filename or "uploaded-report.pdf").name
        if not filename.lower().endswith(".pdf"):
            raise HTTPException(status_code=400, detail="Only PDF files are supported.")

        try:
            store = runtime.ensure_vector_store()
        except RuntimeInitializationError:
            raise HTTPException(
                status_code=503,
                detail="本地 Embedding 或向量库尚未就绪。",
            ) from None

        try:
            model = runtime.ensure_chat_model()
        except ChatModelNotConfigured:
            raise HTTPException(
                status_code=503,
                detail="聊天模型尚未配置，请检查 DeepSeek API Key。",
            ) from None
        except RuntimeInitializationError:
            raise HTTPException(
                status_code=503,
                detail="聊天模型尚未就绪。",
            ) from None

        try:
            with tempfile.TemporaryDirectory() as temp_dir:
                temp_path = Path(temp_dir) / filename
                with temp_path.open("wb") as output:
                    shutil.copyfileobj(file.file, output)
                analysis = analyze_pdf_report(
                    temp_path,
                    source_name=filename,
                    vector_store=store,
                    chat_model=model,
                )
        except PdfParseError as exc:
            status_code = 422 if "does not contain extractable text" in str(exc) else 400
            raise HTTPException(status_code=status_code, detail=str(exc)) from None
        except (FinancialMetricExtractionError, RiskExtractionError, ReportAnalysisError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from None
        finally:
            file.file.close()

        return ReportAnalysisResponse(
            report_id=analysis.report_id,
            metadata={
                "title": analysis.metadata.title,
                "company_name": analysis.metadata.company_name,
                "year": analysis.metadata.year,
                "source_path": analysis.metadata.source_path,
                "page_count": analysis.metadata.page_count,
            },
            chunks=[
                {
                    "text": chunk.text,
                    "source_path": chunk.source_path,
                    "chunk_id": chunk.chunk_id,
                    "page_number": chunk.page_number,
                }
                for chunk in analysis.chunks
            ],
            metrics=analysis.metrics,
            risks=analysis.risks,
        )

    @app.post("/chat/stream")
    def chat_stream(request: ChatRequest) -> StreamingResponse:
        async def events() -> AsyncIterator[str]:
            if runtime.chat_model is None and not settings.has_chat_api_key:
                error = ClientError(
                    code="MODEL_NOT_CONFIGURED",
                    message="聊天模型尚未配置，请检查 DeepSeek API Key。",
                )
                yield format_sse("error", error.__dict__)
                return

            try:
                store = await asyncio.to_thread(runtime.ensure_vector_store)
            except RuntimeInitializationError:
                error = ClientError(
                    code="VECTOR_STORE_NOT_READY",
                    message="本地知识库尚未就绪，请稍后重试。",
                )
                yield format_sse("error", error.__dict__)
                return

            try:
                model = await asyncio.to_thread(runtime.ensure_chat_model)
            except ChatModelNotConfigured:
                error = ClientError(
                    code="MODEL_NOT_CONFIGURED",
                    message="聊天模型尚未配置，请检查 DeepSeek API Key。",
                )
                yield format_sse("error", error.__dict__)
                return
            except RuntimeInitializationError as exc:
                error = map_exception(exc)
                yield format_sse("error", error.__dict__)
                return

            try:
                async for item in stream_learning_agent(
                    request.message,
                    store,
                    model,
                    model_name=resolved_model_name,
                    session_id=request.session_id,
                    session_memory=runtime.session_memory,
                    report_id=request.report_id,
                ):
                    yield format_sse(item["event"], item["data"])
                runtime.mark_chat_model_ready()
            except ChatModelStreamError as exc:
                runtime.mark_chat_model_failed()
                error = map_exception(exc.__cause__ or exc)
                yield format_sse("error", error.__dict__)
            except Exception as exc:
                error = map_exception(exc)
                yield format_sse("error", error.__dict__)

        return StreamingResponse(
            events(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "X-Accel-Buffering": "no",
            },
        )

    return app


app = create_app()
