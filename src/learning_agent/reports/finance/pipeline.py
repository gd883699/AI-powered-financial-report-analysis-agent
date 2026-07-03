import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from learning_agent.knowledge.documents import DocumentChunk
from learning_agent.knowledge.pdf_loader import PdfReportChunk, PdfReportMetadata, load_and_chunk_pdf
from learning_agent.knowledge.retriever import VectorStore
from learning_agent.reports.finance.extraction import extract_financial_metrics
from learning_agent.reports.finance.models import Chunk, Citation, Metric, Risk
from learning_agent.reports.finance.risk_extractor import RISK_TAXONOMY, extract_risks


class ReportAnalysisError(ValueError):
    pass


@dataclass(frozen=True)
class ReportAnalysis:
    report_id: str
    metadata: PdfReportMetadata
    chunks: list[PdfReportChunk]
    metrics: list[Metric]
    risks: list[Risk]


def analyze_pdf_report(
    path: Path,
    *,
    source_name: str,
    vector_store: VectorStore,
    chat_model: Any,
) -> ReportAnalysis:
    pdf_chunks = load_and_chunk_pdf(path, source_name=source_name)
    metadata = pdf_chunks[0].metadata
    report_id = build_report_id(metadata)
    finance_chunks = _finance_chunks(pdf_chunks, report_id)

    vector_store.add_chunks(
        _document_chunks(pdf_chunks, report_id),
        report_id=report_id,
        company=metadata.company_name,
        year=metadata.year,
    )

    financial_metrics = extract_financial_metrics(finance_chunks, chat_model)
    if not financial_metrics:
        raise ReportAnalysisError("financial metric extraction returned no metrics")
    metrics = [
        Metric(
            metric_id=f"{report_id}:metric:{index}",
            report_id=report_id,
            name=metric.name,
            value=metric.value,
            unit=None,
            currency=None,
            citation=Citation(
                report_id=report_id,
                page_number=metric.source_page,
                chunk_id=metric.source_chunk_id,
                excerpt=metric.name,
            ),
        )
        for index, metric in enumerate(financial_metrics, start=1)
    ]

    risk_items = extract_risks(finance_chunks, chat_model)
    if not risk_items:
        raise ReportAnalysisError("risk extraction returned no grounded risks")
    risks = [
        Risk(
            risk_id=f"{report_id}:risk:{index}",
            report_id=report_id,
            category=RISK_TAXONOMY[item.risk_type],
            level=item.severity,
            description=item.description,
            citation=Citation(
                report_id=report_id,
                page_number=item.evidence.page,
                chunk_id=item.evidence.chunk,
                excerpt=item.evidence.excerpt,
            ),
        )
        for index, item in enumerate(risk_items, start=1)
    ]

    return ReportAnalysis(
        report_id=report_id,
        metadata=metadata,
        chunks=pdf_chunks,
        metrics=metrics,
        risks=risks,
    )


def build_report_id(metadata: PdfReportMetadata) -> str:
    base = Path(metadata.source_path).name
    if metadata.year is not None:
        base = f"{base}-{metadata.year}"
    normalized = re.sub(r"[^a-zA-Z0-9]+", "-", base).strip("-").lower()
    return normalized or "uploaded-report"


def _document_chunks(chunks: list[PdfReportChunk], report_id: str) -> list[DocumentChunk]:
    return [
        DocumentChunk(
            text=chunk.text,
            source_path=chunk.source_path,
            chunk_id=chunk.chunk_id,
            report_id=report_id,
            company=chunk.metadata.company_name,
            year=chunk.metadata.year,
        )
        for chunk in chunks
    ]


def _finance_chunks(chunks: list[PdfReportChunk], report_id: str) -> list[Chunk]:
    return [
        Chunk(
            chunk_id=chunk.chunk_id,
            report_id=report_id,
            text=chunk.text,
            page_start=chunk.page_number,
            page_end=chunk.page_number,
        )
        for chunk in chunks
    ]
