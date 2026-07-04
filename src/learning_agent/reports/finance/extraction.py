from __future__ import annotations

import json
import re
from typing import Any

from pydantic import ValidationError

from learning_agent.reports.finance.models import Chunk, FinancialMetric


class FinancialMetricExtractionError(ValueError):
    pass


def build_financial_metric_extraction_prompt(chunks: list[Chunk]) -> str:
    schema = FinancialMetric.model_json_schema()
    chunk_payload = [
        {
            "chunk_id": chunk.chunk_id,
            "page_start": chunk.page_start,
            "page_end": chunk.page_end,
            "text": chunk.text,
        }
        for chunk in chunks
    ]
    return f"""你是财报结构化抽取器。请从给定财报 chunk 中抽取收入、利润、现金流等结构化财务指标。

规则：
1. 只输出 JSON 数组，不要输出 Markdown、解释或额外文本。
2. 每个数组元素必须符合 JSON Schema 中的 FinancialMetric。
3. 只抽取 chunk 原文明确给出的数值，缺少来源时不要输出该指标。
4. source_chunk_id 必须来自输入 chunk_id。
5. source_page 必须位于对应 chunk 的 page_start 到 page_end 范围内。
6. 不得编造、换算或补全财报未明确提供的数值。

JSON Schema:
{json.dumps({"FinancialMetric": schema}, ensure_ascii=False, indent=2)}

财报 chunks:
{json.dumps(chunk_payload, ensure_ascii=False, indent=2)}

只输出 JSON:
"""


def extract_financial_metrics(chunks: list[Chunk], chat_model: Any) -> list[FinancialMetric]:
    prompt = build_financial_metric_extraction_prompt(chunks)
    response = chat_model.invoke(prompt)
    content = response.content if hasattr(response, "content") else str(response)
    metrics = _parse_metric_response(content)
    _validate_metric_sources(metrics, chunks)
    return metrics


def _parse_metric_response(content: str) -> list[FinancialMetric]:
    payload = _strip_json_fence(content.strip())
    try:
        raw = json.loads(payload)
    except json.JSONDecodeError as exc:
        raise FinancialMetricExtractionError("LLM response is not valid JSON") from exc

    if isinstance(raw, dict) and "metrics" in raw:
        raw = raw["metrics"]
    if not isinstance(raw, list):
        raise FinancialMetricExtractionError("LLM response must be a JSON array")

    metrics: list[FinancialMetric] = []
    schema_error: ValidationError | None = None
    for item in raw:
        try:
            metrics.append(FinancialMetric.model_validate(item))
        except ValidationError as exc:
            schema_error = exc

    if metrics:
        return metrics
    if schema_error is not None:
        raise FinancialMetricExtractionError("LLM response does not match FinancialMetric schema") from schema_error
    return []


def _strip_json_fence(content: str) -> str:
    match = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", content, flags=re.DOTALL)
    return match.group(1) if match else content


def _validate_metric_sources(metrics: list[FinancialMetric], chunks: list[Chunk]) -> None:
    chunks_by_id = {chunk.chunk_id: chunk for chunk in chunks}

    for metric in metrics:
        chunk = chunks_by_id.get(metric.source_chunk_id)
        if chunk is None:
            raise FinancialMetricExtractionError(f"unknown source_chunk_id: {metric.source_chunk_id}")
        if metric.source_page < chunk.page_start or metric.source_page > chunk.page_end:
            raise FinancialMetricExtractionError(
                f"source_page outside source chunk page range: {metric.source_page}"
            )
