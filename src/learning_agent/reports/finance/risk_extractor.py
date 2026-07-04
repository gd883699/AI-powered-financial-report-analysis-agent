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
    grounded_risks: list[RiskItem] = []
    for risk in payload.risks:
        grounded_risk = _ground_risk(risk, evidence_chunks)
        if grounded_risk is not None:
            grounded_risks.append(grounded_risk)
    return grounded_risks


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


def _ground_risk(risk: RiskItem, chunks: list[_EvidenceChunk]) -> RiskItem | None:
    chunk_by_id = {chunk.chunk_id: chunk for chunk in chunks}
    chunk = chunk_by_id.get(risk.evidence.chunk)
    if chunk is None:
        return None
    if risk.evidence.page != chunk.page:
        return None

    excerpt = _locate_evidence_excerpt(risk.evidence.excerpt, chunk.text)
    if excerpt is None:
        return None
    if excerpt == risk.evidence.excerpt:
        return risk
    return risk.model_copy(
        update={"evidence": risk.evidence.model_copy(update={"excerpt": excerpt})}
    )


def _locate_evidence_excerpt(excerpt: str, source_text: str) -> str | None:
    exact_excerpt = excerpt.strip()
    if not exact_excerpt:
        return None
    if exact_excerpt in source_text:
        return exact_excerpt

    normalized_excerpt = _normalize_evidence_text(exact_excerpt)
    normalized_source, source_offsets = _normalize_evidence_text_with_offsets(source_text)
    if len(normalized_excerpt) < 6:
        return None
    start = normalized_source.find(normalized_excerpt)
    if start < 0:
        return None

    end = start + len(normalized_excerpt) - 1
    source_start = source_offsets[start]
    source_end = source_offsets[end] + 1
    return source_text[source_start:source_end].strip()


def _normalize_evidence_text(text: str) -> str:
    return "".join(char.casefold() for char in text if char.isalnum())


def _normalize_evidence_text_with_offsets(text: str) -> tuple[str, list[int]]:
    normalized_chars: list[str] = []
    offsets: list[int] = []
    for index, char in enumerate(text):
        if char.isalnum():
            normalized_chars.append(char.casefold())
            offsets.append(index)
    return "".join(normalized_chars), offsets
