from pathlib import Path

import pytest

from learning_agent.knowledge.pdf_loader import PdfParseError, load_and_chunk_pdf


FIXTURES = Path(__file__).parent / "fixtures"


def test_load_and_chunk_pdf_preserves_page_numbers_and_metadata():
    chunks = load_and_chunk_pdf(
        FIXTURES / "sample-annual-report.pdf",
        chunk_size=120,
        chunk_overlap=0,
    )

    assert chunks
    assert {chunk.page_number for chunk in chunks} == {1, 2}
    assert chunks[0].source_path == "sample-annual-report.pdf"
    assert chunks[0].metadata.title == "Example Technology Co Ltd 2025 Annual Report"
    assert chunks[0].metadata.company_name == "Example Technology Co Ltd"
    assert chunks[0].metadata.year == 2025
    assert chunks[0].metadata.page_count == 2
    assert chunks[0].chunk_id == "sample-annual-report.pdf:page-1:chunk-0"
    assert any("Operating revenue" in chunk.text for chunk in chunks)


def test_load_and_chunk_pdf_rejects_broken_pdf_with_clear_error():
    with pytest.raises(PdfParseError, match="Unable to read PDF"):
        load_and_chunk_pdf(FIXTURES / "broken-report.pdf")


def test_load_and_chunk_pdf_rejects_pdf_without_extractable_text(monkeypatch, tmp_path: Path):
    pdf_path = tmp_path / "scan.pdf"
    pdf_path.write_bytes(b"%PDF-1.4\n%%EOF\n")

    class EmptyPage:
        def extract_text(self):
            return ""

    class EmptyReader:
        metadata = None
        pages = [EmptyPage()]

    monkeypatch.setattr(
        "learning_agent.knowledge.pdf_loader.PdfReader",
        lambda path: EmptyReader(),
    )

    with pytest.raises(PdfParseError, match="does not contain extractable text"):
        load_and_chunk_pdf(pdf_path)
