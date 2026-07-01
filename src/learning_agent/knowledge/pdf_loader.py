import re
from dataclasses import dataclass
from pathlib import Path

from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader
from pypdf.errors import PdfReadError


class PdfParseError(ValueError):
    pass


@dataclass(frozen=True)
class PdfReportMetadata:
    title: str | None
    company_name: str | None
    year: int | None
    source_path: str
    page_count: int


@dataclass(frozen=True)
class PdfReportChunk:
    text: str
    source_path: str
    chunk_id: str
    page_number: int
    metadata: PdfReportMetadata


_YEAR_RE = re.compile(r"\b(20\d{2})\b")
_REPORT_TITLE_STOPWORDS_RE = re.compile(
    r"\b(?:annual\s+report|yearly\s+report)\b|年度报告|年报",
    re.IGNORECASE,
)


def load_and_chunk_pdf(
    path: Path,
    chunk_size: int = 800,
    chunk_overlap: int = 120,
    source_name: str | None = None,
) -> list[PdfReportChunk]:
    source_path = source_name or path.name
    reader = _read_pdf(path)
    pages = list(reader.pages)
    page_texts = _extract_page_texts(pages)
    metadata = _build_metadata(reader, source_path, len(pages), page_texts)
    splitter = RecursiveCharacterTextSplitter(chunk_size=chunk_size, chunk_overlap=chunk_overlap)
    chunks: list[PdfReportChunk] = []

    for page_number, text in page_texts:
        for chunk_index, chunk_text in enumerate(splitter.split_text(text)):
            clean_text = chunk_text.strip()
            if not clean_text:
                continue
            chunks.append(
                PdfReportChunk(
                    text=clean_text,
                    source_path=source_path,
                    chunk_id=f"{source_path}:page-{page_number}:chunk-{chunk_index}",
                    page_number=page_number,
                    metadata=metadata,
                )
            )

    if not chunks:
        raise PdfParseError(
            "PDF does not contain extractable text; scanned PDFs are not supported in this version."
        )
    return chunks


def _read_pdf(path: Path):
    try:
        return PdfReader(path)
    except (PdfReadError, OSError, ValueError) as exc:
        raise PdfParseError(f"Unable to read PDF: {path.name}") from exc


def _extract_page_texts(pages) -> list[tuple[int, str]]:
    page_texts: list[tuple[int, str]] = []
    for page_index, page in enumerate(pages, start=1):
        try:
            text = page.extract_text() or ""
        except Exception as exc:
            raise PdfParseError(f"Unable to extract text from PDF page {page_index}") from exc
        clean_text = text.strip()
        if clean_text:
            page_texts.append((page_index, clean_text))
    return page_texts


def _build_metadata(
    reader,
    source_path: str,
    page_count: int,
    page_texts: list[tuple[int, str]],
) -> PdfReportMetadata:
    title = _metadata_title(reader) or _first_non_empty_line(page_texts) or Path(source_path).stem
    year = _extract_year(" ".join([title, source_path, page_texts[0][1] if page_texts else ""]))
    company_name = _extract_company_name(title, year)
    return PdfReportMetadata(
        title=title,
        company_name=company_name,
        year=year,
        source_path=source_path,
        page_count=page_count,
    )


def _metadata_title(reader) -> str | None:
    metadata = getattr(reader, "metadata", None)
    title = getattr(metadata, "title", None) if metadata is not None else None
    if isinstance(title, str) and title.strip():
        return title.strip()
    return None


def _first_non_empty_line(page_texts: list[tuple[int, str]]) -> str | None:
    if not page_texts:
        return None
    for line in page_texts[0][1].splitlines():
        clean_line = line.strip()
        if clean_line:
            return clean_line
    return None


def _extract_year(text: str) -> int | None:
    match = _YEAR_RE.search(text)
    if match is None:
        return None
    return int(match.group(1))


def _extract_company_name(title: str | None, year: int | None) -> str | None:
    if not title:
        return None
    company = title
    if year is not None:
        company = company.replace(str(year), " ")
    company = _REPORT_TITLE_STOPWORDS_RE.sub(" ", company)
    company = re.sub(r"[\s_-]+", " ", company).strip(" -_")
    return company or None
