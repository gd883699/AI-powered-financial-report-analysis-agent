from decimal import Decimal

import pytest
from pydantic import ValidationError

from learning_agent.api.schemas import ReportAnalysisResult
from learning_agent.reports.finance import (
    Chapter,
    Chunk,
    Citation,
    Company,
    Metric,
    Page,
    Report,
    Risk,
)


def test_finance_models_are_importable_and_constructible():
    company = Company(
        company_id="company-600519",
        name="贵州茅台",
        ticker="600519",
        exchange="SSE",
    )
    report = Report(
        report_id="report-600519-2025",
        company=company,
        report_type="annual",
        fiscal_year=2025,
        title="贵州茅台 2025 年年度报告",
        source_file="reports/600519-2025.pdf",
    )
    page = Page(
        page_id="page-1",
        report_id=report.report_id,
        page_number=1,
        text="公司实现营业收入 1,000 亿元。",
    )
    chapter = Chapter(
        chapter_id="chapter-management-discussion",
        report_id=report.report_id,
        title="管理层讨论与分析",
        start_page=10,
        end_page=20,
    )
    chunk = Chunk(
        chunk_id="chunk-1",
        report_id=report.report_id,
        text="营业收入同比增长。",
        page_start=10,
        page_end=11,
        chapter_id=chapter.chapter_id,
    )

    assert report.company == company
    assert page.page_number == 1
    assert chapter.end_page == 20
    assert chunk.chapter_id == chapter.chapter_id


def test_citation_can_be_embedded_in_metric_and_risk():
    citation = Citation(
        report_id="report-600519-2025",
        page_number=42,
        chunk_id="chunk-42",
        excerpt="经营活动产生的现金流量净额下降。",
    )
    metric = Metric(
        metric_id="metric-cash-flow",
        report_id="report-600519-2025",
        name="经营活动现金流量净额",
        value="123.45",
        unit="亿元",
        currency="CNY",
        citation=citation,
    )
    risk = Risk(
        risk_id="risk-cash-flow",
        report_id="report-600519-2025",
        category="现金流风险",
        level="medium",
        description="经营活动现金流下降，需要结合收入确认和回款情况继续分析。",
        citation=citation,
    )

    assert metric.value == Decimal("123.45")
    assert metric.citation.page_number == 42
    assert risk.citation.chunk_id == "chunk-42"


def test_page_numbers_must_be_positive():
    with pytest.raises(ValidationError):
        Page(
            page_id="page-0",
            report_id="report-600519-2025",
            page_number=0,
            text="invalid",
        )


def test_chunk_page_range_must_be_positive_and_ordered():
    with pytest.raises(ValidationError):
        Chunk(
            chunk_id="chunk-invalid",
            report_id="report-600519-2025",
            text="invalid",
            page_start=3,
            page_end=2,
        )


def test_risk_level_is_limited_to_mvp_values():
    citation = Citation(
        report_id="report-600519-2025",
        page_number=7,
        chunk_id=None,
        excerpt="市场需求存在波动。",
    )

    with pytest.raises(ValidationError):
        Risk(
            risk_id="risk-invalid",
            report_id="report-600519-2025",
            category="经营风险",
            level="critical",
            description="invalid",
            citation=citation,
        )


def test_report_analysis_result_groups_domain_outputs():
    citation = Citation(
        report_id="report-600519-2025",
        page_number=8,
        chunk_id="chunk-8",
        excerpt="营业收入增长。",
    )
    result = ReportAnalysisResult(
        report_id="report-600519-2025",
        metrics=[
            Metric(
                metric_id="metric-revenue",
                report_id="report-600519-2025",
                name="营业收入",
                value=Decimal("1000"),
                unit="亿元",
                currency="CNY",
                citation=citation,
            )
        ],
        risks=[],
    )

    assert result.metrics[0].name == "营业收入"
    assert result.risks == []
