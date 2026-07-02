import json
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel, Field, ValidationError

from learning_agent.agent.prompts import build_risk_extraction_prompt as _build_prompt
from learning_agent.reports.finance.models import RiskItem


RISK_TAXONOMY = {
    "operating": "经营风险",
    "financial": "财务风险",
    "compliance": "合规风险",
    "audit": "审计风险",
}


class RiskExtractionError(ValueError):
    pass


class _RiskExtractionPayload(BaseModel):
    risks: list[RiskItem] = Field(default_factory=list)


@dataclass(frozen=True)
class _EvidenceChunk:
    chunk_id: str
    text: str
    page: int


def build_risk_extraction_prompt(chunks: list[Any]) -> str:
    return _build_prompt(_format_chunk_context([_normalize_chunk(chunk) for chunk in chunks]))


def extract_risks(chunks: list[Any], chat_model: Any) -> list[RiskItem]:
    evidence_chunks = [_normalize_chunk(chunk) for chunk in chunks]
    prompt = _build_prompt(_format_chunk_context(evidence_chunks))
    response = chat_model.invoke(prompt)
    content = response.content if hasattr(response, "content") else str(response)
    payload = _parse_payload(content)
    return [
        risk
        for risk in payload.risks
        if _is_grounded(risk, evidence_chunks)
    ]


def _normalize_chunk(chunk: Any) -> _EvidenceChunk:
    chunk_id = str(_read_attr(chunk, "chunk_id"))
    text = str(_read_attr(chunk, "text"))
    page = _read_page(chunk)
    return _EvidenceChunk(chunk_id=chunk_id, text=text, page=page)


def _read_attr(chunk: Any, name: str) -> Any:
    if isinstance(chunk, dict):
        return chunk[name]
    return getattr(chunk, name)


def _read_page(chunk: Any) -> int:
    if isinstance(chunk, dict):
        value = chunk.get("page_number", chunk.get("page_start", chunk.get("page")))
    else:
        value = getattr(chunk, "page_number", None)
        if value is None:
            value = getattr(chunk, "page_start", None)
        if value is None:
            value = getattr(chunk, "page", None)
    if value is None:
        raise RiskExtractionError("risk evidence chunks must include a page number")
    return int(value)


def _format_chunk_context(chunks: list[_EvidenceChunk]) -> str:
    return "\n\n".join(
        f"chunk_id: {chunk.chunk_id}\npage: 第 {chunk.page} 页\ntext:\n{chunk.text}"
        for chunk in chunks
    )


def _parse_payload(content: str) -> _RiskExtractionPayload:
    try:
        raw = json.loads(content)
        if isinstance(raw, list):
            raw = {"risks": raw}
        return _RiskExtractionPayload.model_validate(raw)
    except (json.JSONDecodeError, ValidationError, TypeError) as exc:
        raise RiskExtractionError("risk extraction model returned invalid JSON") from exc


def _is_grounded(risk: RiskItem, chunks: list[_EvidenceChunk]) -> bool:
    chunk_by_id = {chunk.chunk_id: chunk for chunk in chunks}
    chunk = chunk_by_id.get(risk.evidence.chunk)
    if chunk is None:
        return False
    if risk.evidence.page != chunk.page:
        return False
    return risk.evidence.excerpt.strip() in chunk.text
