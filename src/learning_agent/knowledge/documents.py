from dataclasses import dataclass
from pathlib import Path

from langchain_text_splitters import RecursiveCharacterTextSplitter


@dataclass(frozen=True)
class DocumentChunk:
    text: str
    source_path: str
    chunk_id: str
    report_id: str | None = None
    company: str | None = None
    year: int | None = None


def discover_markdown_files(root: Path) -> list[Path]:
    if not root.exists():
        return []
    return sorted(path for path in root.rglob("*.md") if path.is_file())


def load_and_chunk_markdown(root: Path, chunk_size: int = 800, chunk_overlap: int = 120) -> list[DocumentChunk]:
    splitter = RecursiveCharacterTextSplitter(chunk_size=chunk_size, chunk_overlap=chunk_overlap)
    chunks: list[DocumentChunk] = []

    for file_path in discover_markdown_files(root):
        relative_path = file_path.relative_to(root).as_posix()
        text = file_path.read_text(encoding="utf-8")
        for index, chunk_text in enumerate(splitter.split_text(text)):
            clean_text = chunk_text.strip()
            if clean_text:
                chunks.append(
                    DocumentChunk(
                        text=clean_text,
                        source_path=relative_path,
                        chunk_id=f"{relative_path}:{index}",
                    )
                )

    return chunks
