from typing import TypedDict

from learning_agent.knowledge.retriever import RetrievedChunk


class StageEvent(TypedDict):
    stage: str
    message: str


class UnsupportedClaim(TypedDict):
    claim: str
    reason: str


class AgentState(TypedDict, total=False):
    message: str
    report_id: str | None
    memory_context: str
    current_stage: str
    stage_trace: list[str]
    stage_events: list[StageEvent]
    selected_tools: list[str]
    retrieved_chunks: list[RetrievedChunk]
    answer: str
    tools_used: list[str]
    tool_answer_parts: list[str]
    support_required: bool
    verification_status: str
    unsupported_claims: list[UnsupportedClaim]
