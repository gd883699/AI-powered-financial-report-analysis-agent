from collections.abc import Iterator
from typing import Any

from fastapi import FastAPI
from fastapi.responses import StreamingResponse

from learning_agent.agent.graph import run_learning_agent
from learning_agent.api.schemas import ChatRequest
from learning_agent.api.sse import format_sse
from learning_agent.config import get_settings
from learning_agent.knowledge.indexer import index_markdown_directory
from learning_agent.knowledge.retriever import InMemoryVectorStore, MilvusVectorStore, VectorStore
from learning_agent.llm.factory import build_chat_model, build_embeddings, build_milvus_uri


def create_app(
    vector_store: VectorStore | None = None,
    chat_model: Any | None = None,
    has_api_key: bool | None = None,
) -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.app_name)
    chat_api_key_ready = settings.has_chat_api_key if has_api_key is None else has_api_key

    if vector_store is None and settings.has_chat_api_key:
        from langchain_community.vectorstores.milvus import Milvus

        raw_store = Milvus(
            embedding_function=build_embeddings(settings),
            collection_name=settings.milvus_collection,
            connection_args={"uri": build_milvus_uri(settings)},
            auto_id=True,
        )
        store = MilvusVectorStore(raw_store)
    else:
        store = vector_store or InMemoryVectorStore()

    model = chat_model
    if model is None and settings.has_chat_api_key:
        model = build_chat_model(settings)

    @app.get("/health")
    def health() -> dict[str, object]:
        return {"status": "ok", "has_chat_api_key": chat_api_key_ready}

    @app.post("/documents/index")
    def index_documents():
        return index_markdown_directory(settings.knowledge_base_dir, store)

    @app.post("/chat/stream")
    def chat_stream(request: ChatRequest) -> StreamingResponse:
        def events() -> Iterator[str]:
            try:
                if model is None:
                    yield format_sse("error", {"message": "chat model is not configured"})
                    return

                result = run_learning_agent(request.message, store, model)
                yield format_sse("delta", {"text": result.get("answer", "")})
                sources = [
                    {"path": chunk.source_path, "title": None, "chunk_id": chunk.chunk_id}
                    for chunk in result.get("retrieved_chunks", [])
                ]
                yield format_sse("metadata", {"sources": sources, "tools_used": result.get("tools_used", [])})
            except Exception as exc:
                yield format_sse("error", {"message": str(exc)})

        return StreamingResponse(events(), media_type="text/event-stream")

    return app


app = create_app()
