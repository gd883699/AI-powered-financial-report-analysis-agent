import json
from decimal import Decimal

import pytest

from learning_agent.reports.finance import Chunk
from learning_agent.reports.finance.extraction import (
    FinancialMetricExtractionError,
    build_financial_metric_extraction_prompt,
    extract_financial_metrics,
)
from learning_agent.reports.finance.models import FinancialMetric


class FakeChatModel:
    def __init__(self, payload: object) -> None:
        self.payload = payload
        self.prompt = ""

    def invoke(self, prompt: str):
        self.prompt = prompt

        class Response:
            def __init__(self, content: str) -> None:
                self.content = content

        return Response(json.dumps(self.payload, ensure_ascii=False))


def test_financial_metric_schema_requires_source_page_and_chunk():
    metric = FinancialMetric(
        name="营业收入",
        value="1250.30",
        period="2025 年度",
        source_page=42,
        source_chunk_id="chunk-42",
    )

    assert metric.value == Decimal("1250.30")
    assert metric.source_page == 42
    assert metric.source_chunk_id == "chunk-42"


def test_extraction_prompt_contains_strict_json_schema_and_source_rules():
    chunks = [
        Chunk(
            chunk_id="chunk-42",
            report_id="report-2025",
            text="2025 年公司实现营业收入 1,250.30 亿元。",
            page_start=42,
            page_end=42,
        )
    ]

    prompt = build_financial_metric_extraction_prompt(chunks)

    assert "JSON Schema" in prompt
    assert '"FinancialMetric"' in prompt
    assert "source_chunk_id" in prompt
    assert "source_page" in prompt
    assert "不得编造" in prompt
    assert "chunk-42" in prompt


def test_extract_financial_metrics_from_mock_llm_response():
    chunks = [
        Chunk(
            chunk_id="chunk-42",
            report_id="report-2025",
            text="2025 年公司实现营业收入 1,250.30 亿元，归母净利润 230.10 亿元。",
            page_start=42,
            page_end=43,
        )
    ]
    model = FakeChatModel(
        [
            {
                "name": "营业收入",
                "value": "1250.30",
                "period": "2025 年度",
                "source_page": 42,
                "source_chunk_id": "chunk-42",
            },
            {
                "name": "归母净利润",
                "value": "230.10",
                "period": "2025 年度",
                "source_page": 43,
                "source_chunk_id": "chunk-42",
            },
        ]
    )

    metrics = extract_financial_metrics(chunks, model)

    assert [metric.name for metric in metrics] == ["营业收入", "归母净利润"]
    assert metrics[0].value == Decimal("1250.30")
    assert "只输出 JSON" in model.prompt


def test_extract_financial_metrics_rejects_unknown_source_chunk():
    chunks = [
        Chunk(
            chunk_id="chunk-42",
            report_id="report-2025",
            text="营业收入 1,250.30 亿元。",
            page_start=42,
            page_end=42,
        )
    ]
    model = FakeChatModel(
        [
            {
                "name": "营业收入",
                "value": "1250.30",
                "period": "2025 年度",
                "source_page": 42,
                "source_chunk_id": "missing-chunk",
            }
        ]
    )

    with pytest.raises(FinancialMetricExtractionError, match="unknown source_chunk_id"):
        extract_financial_metrics(chunks, model)


def test_extract_financial_metrics_rejects_page_outside_source_chunk():
    chunks = [
        Chunk(
            chunk_id="chunk-42",
            report_id="report-2025",
            text="营业收入 1,250.30 亿元。",
            page_start=42,
            page_end=42,
        )
    ]
    model = FakeChatModel(
        [
            {
                "name": "营业收入",
                "value": "1250.30",
                "period": "2025 年度",
                "source_page": 99,
                "source_chunk_id": "chunk-42",
            }
        ]
    )

    with pytest.raises(FinancialMetricExtractionError, match="outside source chunk page range"):
        extract_financial_metrics(chunks, model)
