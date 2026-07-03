import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from learning_agent.knowledge.documents import DocumentChunk
from learning_agent.knowledge.retriever import InMemoryVectorStore
from learning_agent.reports.finance import Chunk
from learning_agent.reports.finance.extraction import extract_financial_metrics
from learning_agent.reports.finance.risk_extractor import extract_risks


FIXTURES_DIR = Path(__file__).parent / "fixtures" / "financial_reports"
GOLDEN_DIR = Path(__file__).parent / "fixtures" / "golden"


class MockResponse:
    def __init__(self, content: str) -> None:
        self.content = content


class MockJsonModel:
    def __init__(self, payload: Any) -> None:
        self.payload = payload
        self.prompt = ""

    def invoke(self, prompt: str) -> MockResponse:
        self.prompt = prompt
        return MockResponse(json.dumps(self.payload, ensure_ascii=False))


@dataclass(frozen=True)
class MiniReport:
    report_id: str
    company: str
    year: int
    source_path: str
    chunks: list[Chunk]


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _load_report(report_id: str) -> MiniReport:
    payload = _load_json(FIXTURES_DIR / f"{report_id}.json")
    chunks = [
        Chunk(
            chunk_id=chunk["chunk_id"],
            report_id=payload["report_id"],
            text=chunk["text"],
            page_start=chunk["page_start"],
            page_end=chunk["page_end"],
        )
        for chunk in payload["chunks"]
    ]
    return MiniReport(
        report_id=payload["report_id"],
        company=payload["company"],
        year=payload["year"],
        source_path=payload["source_path"],
        chunks=chunks,
    )


def _document_chunks(report: MiniReport) -> list[DocumentChunk]:
    return [
        DocumentChunk(
            text=chunk.text,
            source_path=report.source_path,
            chunk_id=chunk.chunk_id,
            report_id=report.report_id,
            company=report.company,
            year=report.year,
        )
        for chunk in report.chunks
    ]


def test_metrics_extraction():
    report = _load_report("alpha-2025")
    golden = _load_json(GOLDEN_DIR / "alpha-2025.metrics.json")

    metrics = extract_financial_metrics(report.chunks, MockJsonModel(golden))

    assert [metric.model_dump(mode="json") for metric in metrics] == golden


def test_risk_extraction():
    report = _load_report("alpha-2025")
    golden = _load_json(GOLDEN_DIR / "alpha-2025.risks.json")

    risks = extract_risks(report.chunks, MockJsonModel({"risks": golden}))

    assert [risk.model_dump(mode="json") for risk in risks] == golden


def test_report_rag_isolation():
    alpha = _load_report("alpha-2025")
    beta = _load_report("beta-2025")
    store = InMemoryVectorStore()
    store.add_chunks(
        _document_chunks(alpha),
        report_id=alpha.report_id,
        company=alpha.company,
        year=alpha.year,
    )
    store.add_chunks(
        _document_chunks(beta),
        report_id=beta.report_id,
        company=beta.company,
        year=beta.year,
    )

    alpha_results = store.search("销售总额", limit=10, report_id=alpha.report_id)
    beta_results = store.search("销售总额", limit=10, report_id=beta.report_id)

    assert alpha_results
    assert all(result.report_id == alpha.report_id for result in alpha_results)
    assert "销售总额" in alpha_results[0].text
    assert beta_results == []


def test_citation_page_accuracy():
    report = _load_report("alpha-2025")
    metric_golden = _load_json(GOLDEN_DIR / "alpha-2025.metrics.json")
    risk_golden = _load_json(GOLDEN_DIR / "alpha-2025.risks.json")

    metrics = extract_financial_metrics(report.chunks, MockJsonModel(metric_golden))
    risks = extract_risks(report.chunks, MockJsonModel({"risks": risk_golden}))
    chunk_pages = {chunk.chunk_id: (chunk.page_start, chunk.page_end) for chunk in report.chunks}

    for metric in metrics:
        page_start, page_end = chunk_pages[metric.source_chunk_id]
        assert page_start <= metric.source_page <= page_end

    for risk in risks:
        page_start, page_end = chunk_pages[risk.evidence.chunk]
        assert page_start <= risk.evidence.page <= page_end
        source_text = next(chunk.text for chunk in report.chunks if chunk.chunk_id == risk.evidence.chunk)
        assert risk.evidence.excerpt in source_text
