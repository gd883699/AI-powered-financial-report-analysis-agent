from collections.abc import AsyncIterator
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

from learning_agent.agent.streaming import stream_learning_agent
from learning_agent.api.errors import ClientError, map_exception
from learning_agent.api.schemas import ChatRequest, HealthResponse, IndexResult
from learning_agent.api.sse import format_sse
from learning_agent.config import get_settings
from learning_agent.knowledge.embeddings import build_embeddings
from learning_agent.knowledge.indexer import index_markdown_directory
from learning_agent.knowledge.retriever import (
    InMemoryVectorStore,
    MilvusVectorStore,
    VectorStore,
)
from learning_agent.llm.factory import build_chat_model, build_milvus_uri


def create_app(
    vector_store: VectorStore | None = None,
    chat_model: Any | None = None,
    chat_model_ready: bool | None = None,
    embedding_model_ready: bool | None = None,
    vector_store_ready: bool | None = None,
    chat_model_name: str | None = None,
    frontend_origin: str | None = None,
) -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.app_name)

    origin = frontend_origin or settings.frontend_origin
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[origin],
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type"],
    )

    model = chat_model
    store = vector_store
    resolved_chat_ready = chat_model_ready if chat_model_ready is not None else model is not None
    resolved_embedding_ready = (
        embedding_model_ready if embedding_model_ready is not None else store is not None
    )
    resolved_vector_ready = (
        vector_store_ready if vector_store_ready is not None else store is not None
    )

    if model is None and settings.has_chat_api_key:
        try:
            model = build_chat_model(settings)
            resolved_chat_ready = True
        except Exception:
            resolved_chat_ready = False

    if store is None:
        try:
            from langchain_community.vectorstores.milvus import Milvus

            embeddings = build_embeddings(settings)
            raw_store = Milvus(
                embedding_function=embeddings,
                collection_name=settings.milvus_collection,
                connection_args={"uri": build_milvus_uri(settings)},
                auto_id=True,
            )
            store = MilvusVectorStore(raw_store)
            resolved_embedding_ready = True
            resolved_vector_ready = True
        except Exception:
            store = InMemoryVectorStore()
            resolved_embedding_ready = False
            resolved_vector_ready = False

    resolved_model_name = chat_model_name or settings.chat_model

    @app.get("/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        return HealthResponse(
            status="ok",
            chat_model_ready=resolved_chat_ready,
            embedding_model_ready=resolved_embedding_ready,
            vector_store_ready=resolved_vector_ready,
            chat_model=resolved_model_name,
        )

    @app.post("/documents/index", response_model=IndexResult)
    def index_documents() -> IndexResult:
        if not resolved_embedding_ready or not resolved_vector_ready:
            raise HTTPException(
                status_code=503,
                detail="本地 Embedding 或向量库尚未就绪。",
            )
        return index_markdown_directory(
            settings.knowledge_base_dir,
            store,
            settings.embedding_model,
        )

    @app.post("/chat/stream")
    def chat_stream(request: ChatRequest) -> StreamingResponse:
        async def events() -> AsyncIterator[str]:
            if model is None:
                error = ClientError(
                    code="MODEL_NOT_CONFIGURED",
                    message="聊天模型尚未配置，请检查 DeepSeek API Key。",
                )
                yield format_sse("error", error.__dict__)
                return

            try:
                async for item in stream_learning_agent(
                    request.message,
                    store,
                    model,
                    model_name=resolved_model_name,
                ):
                    yield format_sse(item["event"], item["data"])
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
