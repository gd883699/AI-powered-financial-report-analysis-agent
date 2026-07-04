import hashlib
import json
import re
from dataclasses import dataclass
from typing import Protocol

from learning_agent.knowledge.documents import DocumentChunk


@dataclass(frozen=True)
class RetrievedChunk:
    text: str
    source_path: str
    chunk_id: str
    score: float
    report_id: str | None = None
    company: str | None = None
    year: int | None = None
    page_number: int | None = None


class VectorStore(Protocol):
    def add_chunks(
        self,
        chunks: list[DocumentChunk],
        report_id: str | None = None,
        company: str | None = None,
        year: int | None = None,
    ) -> None: ...

    def search(
        self,
        query: str,
        limit: int = 4,
        report_id: str | None = None,
        company: str | None = None,
        year: int | None = None,
    ) -> list[RetrievedChunk]: ...


def _chunk_key(chunk: DocumentChunk) -> str:
    payload = {
        "report_id": chunk.report_id or "",
        "source_path": chunk.source_path,
        "chunk_id": chunk.chunk_id,
        "text": chunk.text,
    }
    encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _page_number_from_chunk_id(chunk_id: str) -> int | None:
    match = re.search(r":page-(\d+):", chunk_id)
    if match is None:
        return None
    return int(match.group(1))


def _with_report_metadata(
    chunk: DocumentChunk,
    report_id: str | None,
    company: str | None,
    year: int | None,
) -> DocumentChunk:
    return DocumentChunk(
        text=chunk.text,
        source_path=chunk.source_path,
        chunk_id=chunk.chunk_id,
        report_id=report_id if report_id is not None else chunk.report_id,
        company=company if company is not None else chunk.company,
        year=year if year is not None else chunk.year,
    )


def _matches_filters(
    chunk: DocumentChunk,
    report_id: str | None = None,
    company: str | None = None,
    year: int | None = None,
) -> bool:
    if report_id is not None and chunk.report_id != report_id:
        return False
    if company is not None and chunk.company != company:
        return False
    if year is not None and chunk.year != year:
        return False
    return True


def _escape_filter_value(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


def _metadata_filter(
    report_id: str | None = None,
    company: str | None = None,
    year: int | None = None,
) -> str | None:
    parts = []
    if report_id is not None:
        parts.append(f'report_id == "{_escape_filter_value(report_id)}"')
    if company is not None:
        parts.append(f'company == "{_escape_filter_value(company)}"')
    if year is not None:
        parts.append(f"year == {year}")
    return " and ".join(parts) if parts else None


def _query_terms(query: str) -> set[str]:
    normalized = query.lower()
    terms = {term for term in re.split(r"\W+", normalized) if term}
    cjk_text = "".join(re.findall(r"[\u4e00-\u9fff]", normalized))
    terms.update(cjk_text[index : index + 2] for index in range(max(len(cjk_text) - 1, 0)))
    return terms


class InMemoryVectorStore:
    def __init__(self) -> None:
        self._chunks: list[DocumentChunk] = []

    def add_chunks(
        self,
        chunks: list[DocumentChunk],
        report_id: str | None = None,
        company: str | None = None,
        year: int | None = None,
    ) -> None:
        enriched = [_with_report_metadata(chunk, report_id, company, year) for chunk in chunks]
        if report_id is not None:
            self._chunks = [chunk for chunk in self._chunks if chunk.report_id != report_id]

        new_keys = {_chunk_key(chunk) for chunk in enriched}
        self._chunks = [chunk for chunk in self._chunks if _chunk_key(chunk) not in new_keys]
        self._chunks.extend(enriched)

    def search(
        self,
        query: str,
        limit: int = 4,
        report_id: str | None = None,
        company: str | None = None,
        year: int | None = None,
    ) -> list[RetrievedChunk]:
        query_terms = _query_terms(query)
        scored: list[RetrievedChunk] = []

        for chunk in self._chunks:
            if not _matches_filters(chunk, report_id=report_id, company=company, year=year):
                continue
            text_lower = chunk.text.lower()
            score = 1.0 if any(term in text_lower for term in query_terms) else 0.0
            if score > 0:
                scored.append(
                    RetrievedChunk(
                        text=chunk.text,
                        source_path=chunk.source_path,
                        chunk_id=chunk.chunk_id,
                        score=score,
                        report_id=chunk.report_id,
                        company=chunk.company,
                        year=chunk.year,
                        page_number=_page_number_from_chunk_id(chunk.chunk_id),
                    )
                )

        return scored[:limit]


class MilvusVectorStore:
    def __init__(self, vector_store) -> None:
        self._vector_store = vector_store

    def add_chunks(
        self,
        chunks: list[DocumentChunk],
        report_id: str | None = None,
        company: str | None = None,
        year: int | None = None,
    ) -> None:
        chunks = [_with_report_metadata(chunk, report_id, company, year) for chunk in chunks]
        texts = [chunk.text for chunk in chunks]
        metadatas = [
            {
                "source_path": chunk.source_path,
                "chunk_id": chunk.chunk_id,
                "report_id": chunk.report_id,
                "company": chunk.company,
                "year": chunk.year,
            }
            for chunk in chunks
        ]
        if texts:
            self._vector_store.add_texts(texts=texts, metadatas=metadatas)

    def search(
        self,
        query: str,
        limit: int = 4,
        report_id: str | None = None,
        company: str | None = None,
        year: int | None = None,
    ) -> list[RetrievedChunk]:
        filter_expression = _metadata_filter(report_id=report_id, company=company, year=year)
        search_kwargs = {"k": limit}
        if filter_expression is not None:
            search_kwargs["expr"] = filter_expression
        docs_with_scores = self._vector_store.similarity_search_with_score(query, **search_kwargs)
        results = []
        for doc, score in docs_with_scores:
            chunk = DocumentChunk(
                text=doc.page_content,
                source_path=str(doc.metadata.get("source_path", "")),
                chunk_id=str(doc.metadata.get("chunk_id", "")),
                report_id=doc.metadata.get("report_id"),
                company=doc.metadata.get("company"),
                year=doc.metadata.get("year"),
            )
            if not _matches_filters(chunk, report_id=report_id, company=company, year=year):
                continue
            results.append(
                RetrievedChunk(
                    text=chunk.text,
                    source_path=chunk.source_path,
                    chunk_id=chunk.chunk_id,
                    score=float(score),
                    report_id=chunk.report_id,
                    company=chunk.company,
                    year=chunk.year,
                    page_number=_page_number_from_chunk_id(chunk.chunk_id),
                )
            )
        return results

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

    def add_chunks(
        self,
        chunks: list[DocumentChunk],
        report_id: str | None = None,
        company: str | None = None,
        year: int | None = None,
    ) -> None:
        if not chunks:
            return

        chunks = [_with_report_metadata(chunk, report_id, company, year) for chunk in chunks]
        vectors = self._embeddings.embed_documents([chunk.text for chunk in chunks])
        self._ensure_collection(len(vectors[0]))
        delete_report_id = report_id if report_id is not None else chunks[0].report_id or ""
        delete_filter = _metadata_filter(report_id=delete_report_id)
        self._client.delete(collection_name=self._collection_name, filter=delete_filter)
        self._client.insert(
            collection_name=self._collection_name,
            data=[
                {
                    "chunk_key": _chunk_key(chunk),
                    "vector": vector,
                    "text": chunk.text,
                    "source_path": chunk.source_path,
                    "chunk_id": chunk.chunk_id,
                    "report_id": chunk.report_id or "",
                    "company": chunk.company or "",
                    "year": chunk.year or 0,
                }
                for chunk, vector in zip(chunks, vectors, strict=True)
            ],
        )

    def search(
        self,
        query: str,
        limit: int = 4,
        report_id: str | None = None,
        company: str | None = None,
        year: int | None = None,
    ) -> list[RetrievedChunk]:
        vector = self._embeddings.embed_query(query)
        self._ensure_collection(len(vector))
        self._load_collection_for_search()
        filter_expression = _metadata_filter(report_id=report_id, company=company, year=year)
        search_kwargs = {
            "collection_name": self._collection_name,
            "data": [vector],
            "limit": limit,
            "output_fields": ["text", "source_path", "chunk_id", "report_id", "company", "year"],
        }
        if filter_expression is not None:
            search_kwargs["filter"] = filter_expression
        results = self._client.search(
            **search_kwargs,
        )
        return [
            RetrievedChunk(
                text=str(item.get("entity", {}).get("text", "")),
                source_path=str(item.get("entity", {}).get("source_path", "")),
                chunk_id=str(item.get("entity", {}).get("chunk_id", "")),
                score=float(item.get("distance", 0.0)),
                report_id=str(item.get("entity", {}).get("report_id", "")) or None,
                company=str(item.get("entity", {}).get("company", "")) or None,
                year=int(item.get("entity", {}).get("year", 0)) or None,
                page_number=_page_number_from_chunk_id(str(item.get("entity", {}).get("chunk_id", ""))),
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
        if callable(getattr(self._client, "create_schema", None)) and callable(
            getattr(self._client, "prepare_index_params", None)
        ):
            self._create_report_collection(dimension)
            return
        self._client.create_collection(
            collection_name=self._collection_name,
            dimension=dimension,
            metric_type="COSINE",
            auto_id=True,
        )

    def _load_collection_for_search(self) -> None:
        load_collection = getattr(self._client, "load_collection", None)
        if callable(load_collection):
            load_collection(collection_name=self._collection_name)

    def _create_report_collection(self, dimension: int) -> None:
        from pymilvus import DataType

        schema = self._client.create_schema(auto_id=False, enable_dynamic_field=False)
        schema.add_field(field_name="chunk_key", datatype=DataType.VARCHAR, is_primary=True, max_length=64)
        schema.add_field(field_name="vector", datatype=DataType.FLOAT_VECTOR, dim=dimension)
        schema.add_field(field_name="text", datatype=DataType.VARCHAR, max_length=8192)
        schema.add_field(field_name="source_path", datatype=DataType.VARCHAR, max_length=1024)
        schema.add_field(field_name="chunk_id", datatype=DataType.VARCHAR, max_length=512)
        schema.add_field(field_name="report_id", datatype=DataType.VARCHAR, max_length=256)
        schema.add_field(field_name="company", datatype=DataType.VARCHAR, max_length=256)
        schema.add_field(field_name="year", datatype=DataType.INT64)

        index_params = self._client.prepare_index_params()
        index_params.add_index(field_name="vector", index_type="AUTOINDEX", metric_type="COSINE")
        self._client.create_collection(
            collection_name=self._collection_name,
            schema=schema,
            index_params=index_params,
        )
