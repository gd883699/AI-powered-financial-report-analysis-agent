from pathlib import Path

from learning_agent.api.schemas import IndexResult
from learning_agent.knowledge.documents import discover_markdown_files, load_and_chunk_markdown
from learning_agent.knowledge.retriever import VectorStore


def index_markdown_directory(
    root: Path,
    vector_store: VectorStore,
    embedding_model: str,
    report_id: str | None = None,
    company: str | None = None,
    year: int | None = None,
) -> IndexResult:
    files = discover_markdown_files(root)
    chunks = load_and_chunk_markdown(root)
    vector_store.add_chunks(chunks, report_id=report_id, company=company, year=year)
    return IndexResult(
        files_indexed=len(files),
        chunks_indexed=len(chunks),
        embedding_model=embedding_model,
        message=f"Indexed {len(files)} files into {len(chunks)} chunks",
    )
