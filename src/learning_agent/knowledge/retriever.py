from dataclasses import dataclass
from typing import Protocol

from learning_agent.knowledge.documents import DocumentChunk


@dataclass(frozen=True)
class RetrievedChunk:
    text: str
    source_path: str
    chunk_id: str
    score: float


class VectorStore(Protocol):
    def add_chunks(self, chunks: list[DocumentChunk]) -> None: ...

    def search(self, query: str, limit: int = 4) -> list[RetrievedChunk]: ...


class InMemoryVectorStore:
    def __init__(self) -> None:
        self._chunks: list[DocumentChunk] = []

    def add_chunks(self, chunks: list[DocumentChunk]) -> None:
        self._chunks.extend(chunks)

    def search(self, query: str, limit: int = 4) -> list[RetrievedChunk]:
        query_terms = {term.lower() for term in query.split() if term.strip()}
        scored: list[RetrievedChunk] = []

        for chunk in self._chunks:
            text_lower = chunk.text.lower()
            score = 1.0 if any(term in text_lower for term in query_terms) else 0.0
            if score > 0:
                scored.append(
                    RetrievedChunk(
                        text=chunk.text,
                        source_path=chunk.source_path,
                        chunk_id=chunk.chunk_id,
                        score=score,
                    )
                )

        return scored[:limit]


class MilvusVectorStore:
    def __init__(self, vector_store) -> None:
        self._vector_store = vector_store

    def add_chunks(self, chunks: list[DocumentChunk]) -> None:
        texts = [chunk.text for chunk in chunks]
        metadatas = [{"source_path": chunk.source_path, "chunk_id": chunk.chunk_id} for chunk in chunks]
        if texts:
            self._vector_store.add_texts(texts=texts, metadatas=metadatas)

    def search(self, query: str, limit: int = 4) -> list[RetrievedChunk]:
        docs_with_scores = self._vector_store.similarity_search_with_score(query, k=limit)
        return [
            RetrievedChunk(
                text=doc.page_content,
                source_path=str(doc.metadata.get("source_path", "")),
                chunk_id=str(doc.metadata.get("chunk_id", "")),
                score=float(score),
            )
            for doc, score in docs_with_scores
        ]

    def close(self) -> None:
        close = getattr(self._vector_store, "close", None)
        if callable(close):
            close()
            return

        disconnect = getattr(self._vector_store, "disconnect", None)
        if callable(disconnect):
            disconnect()


class MilvusClientVectorStore:
    def __init__(self, client, collection_name: str, embeddings) -> None:
        self._client = client
        self._collection_name = collection_name
        self._embeddings = embeddings

    def add_chunks(self, chunks: list[DocumentChunk]) -> None:
        if not chunks:
            return

        vectors = self._embeddings.embed_documents([chunk.text for chunk in chunks])
        self._ensure_collection(len(vectors[0]))
        self._client.insert(
            collection_name=self._collection_name,
            data=[
                {
                    "vector": vector,
                    "text": chunk.text,
                    "source_path": chunk.source_path,
                    "chunk_id": chunk.chunk_id,
                }
                for chunk, vector in zip(chunks, vectors, strict=True)
            ],
        )

    def search(self, query: str, limit: int = 4) -> list[RetrievedChunk]:
        vector = self._embeddings.embed_query(query)
        self._ensure_collection(len(vector))
        results = self._client.search(
            collection_name=self._collection_name,
            data=[vector],
            limit=limit,
            output_fields=["text", "source_path", "chunk_id"],
        )
        return [
            RetrievedChunk(
                text=str(item.get("entity", {}).get("text", "")),
                source_path=str(item.get("entity", {}).get("source_path", "")),
                chunk_id=str(item.get("entity", {}).get("chunk_id", "")),
                score=float(item.get("distance", 0.0)),
            )
            for item in (results[0] if results else [])
        ]

    def close(self) -> None:
        close = getattr(self._client, "close", None)
        if callable(close):
            close()

    def _ensure_collection(self, dimension: int) -> None:
        if self._client.has_collection(self._collection_name):
            return
        self._client.create_collection(
            collection_name=self._collection_name,
            dimension=dimension,
            metric_type="COSINE",
            auto_id=True,
        )
