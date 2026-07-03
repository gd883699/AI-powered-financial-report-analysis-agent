import re
from typing import Any

from langgraph.graph import END, StateGraph

from learning_agent.agent.prompts import build_answer_prompt
from learning_agent.agent.state import AgentState, StageEvent, UnsupportedClaim
from learning_agent.knowledge.retriever import VectorStore
from learning_agent.tools.calculator import calculate
from learning_agent.tools.learning_notes import search_learning_notes
from learning_agent.tools.study_plan import create_study_plan


_CALCULATION_TEXT_REPLACEMENTS = {
    "乘以": "*",
    "除以": "/",
}
_CALCULATION_CANDIDATE_RE = re.compile(r"\d[\d\s+\-*/%.()]*")
_BINARY_OPERATION_RE = re.compile(r"\d\s*(?:\*\*|//|[+\-*/%])\s*\d")

READING_STAGE = "reading"
RESEARCH_STAGE = "research"
VERIFICATION_STAGE = "verification"

_STAGE_MESSAGES = {
    READING_STAGE: "正在阅读问题并规划分析路径",
    RESEARCH_STAGE: "正在检索资料并执行研究工具",
    VERIFICATION_STAGE: "正在校验回答依据",
}

_UNSUPPORTED_REASON = "回答需要知识库依据，但检索未返回可引用来源。"


def _normalized_calculation_text(message: str) -> str:
    normalized = message
    for source, replacement in _CALCULATION_TEXT_REPLACEMENTS.items():
        normalized = normalized.replace(source, replacement)
    return normalized


def _extract_calculation_expression(message: str) -> str | None:
    normalized = _normalized_calculation_text(message)
    for candidate in _CALCULATION_CANDIDATE_RE.findall(normalized):
        expression = candidate.strip()
        if _BINARY_OPERATION_RE.search(expression):
            return expression
    return None


def choose_tools(message: str) -> list[str]:
    normalized = message.lower()
    tools: list[str] = []

    if any(keyword in normalized for keyword in ["笔记", "知识库", "根据我的", "markdown", "langgraph", "python"]):
        tools.append("search_learning_notes")
    if any(keyword in normalized for keyword in ["计划", "学习路线", "一周", "7 天", "七天"]):
        if "search_learning_notes" not in tools:
            tools.append("search_learning_notes")
        tools.append("create_study_plan")
    if _extract_calculation_expression(normalized):
        tools = ["calculate"]

    return tools


def _append_stage(state: AgentState, stage: str) -> AgentState:
    stage_trace = [*state.get("stage_trace", []), stage]
    stage_events: list[StageEvent] = [
        *state.get("stage_events", []),
        {"stage": stage, "message": _STAGE_MESSAGES[stage]},
    ]
    return {
        **state,
        "current_stage": stage,
        "stage_trace": stage_trace,
        "stage_events": stage_events,
    }


def reading_stage(state: AgentState) -> AgentState:
    selected_tools = choose_tools(state["message"])
    if (
        state.get("report_id")
        and "calculate" not in selected_tools
        and "search_learning_notes" not in selected_tools
    ):
        selected_tools.append("search_learning_notes")
    support_required = "search_learning_notes" in selected_tools
    return {
        **_append_stage(state, READING_STAGE),
        "selected_tools": selected_tools,
        "support_required": support_required,
    }


def route_tools(state: AgentState) -> AgentState:
    return reading_stage(state)


def run_tools(state: AgentState, vector_store: VectorStore) -> AgentState:
    selected = state.get("selected_tools", [])
    retrieved_chunks = []
    tools_used = []
    answer_parts = []

    if "search_learning_notes" in selected:
        retrieved_chunks = search_learning_notes(
            state["message"],
            vector_store,
            report_id=state.get("report_id"),
        )
        tools_used.append("search_learning_notes")
    if "create_study_plan" in selected:
        plan = create_study_plan(state["message"], days=7)
        answer_parts.append(plan.model_dump_json())
        tools_used.append("create_study_plan")
    if "calculate" in selected:
        expression = _extract_calculation_expression(state["message"])
        if expression is None:
            raise ValueError("No calculation expression found")
        answer_parts.append(calculate(expression))
        tools_used.append("calculate")

    return {
        **state,
        "retrieved_chunks": retrieved_chunks,
        "tools_used": tools_used,
        "tool_answer_parts": answer_parts,
    }


def research_tools_stage(state: AgentState, vector_store: VectorStore) -> AgentState:
    state = _append_stage(state, RESEARCH_STAGE)
    return run_tools(state, vector_store)


def research_stage(state: AgentState, vector_store: VectorStore, chat_model: Any) -> AgentState:
    state = research_tools_stage(state, vector_store)
    chunks = state.get("retrieved_chunks", [])
    context = "\n\n".join(format_context_chunk(chunk) for chunk in chunks)
    tool_results = "\n\n".join(state.get("tool_answer_parts", []))
    prompt = build_answer_prompt(
        state["message"],
        context,
        tool_results,
        state.get("memory_context", ""),
    )
    response = chat_model.invoke(prompt)
    content = response.content if hasattr(response, "content") else str(response)
    return {**state, "answer": content}


def _unsupported_claims(state: AgentState) -> list[UnsupportedClaim]:
    if not state.get("support_required"):
        return []
    if state.get("retrieved_chunks"):
        return []
    return [{"claim": state["message"], "reason": _UNSUPPORTED_REASON}]


def verification_stage(state: AgentState) -> AgentState:
    state = _append_stage(state, VERIFICATION_STAGE)
    unsupported_claims = _unsupported_claims(state)
    if unsupported_claims:
        verification_status = "unsupported"
    elif state.get("support_required"):
        verification_status = "supported"
    else:
        verification_status = "not_required"
    return {
        **state,
        "verification_status": verification_status,
        "unsupported_claims": unsupported_claims,
    }


def build_graph(vector_store: VectorStore, chat_model: Any):
    graph = StateGraph(AgentState)
    graph.add_node(READING_STAGE, reading_stage)
    graph.add_node(RESEARCH_STAGE, lambda state: research_stage(state, vector_store, chat_model))
    graph.add_node(VERIFICATION_STAGE, verification_stage)
    graph.set_entry_point(READING_STAGE)
    graph.add_edge(READING_STAGE, RESEARCH_STAGE)
    graph.add_edge(RESEARCH_STAGE, VERIFICATION_STAGE)
    graph.add_edge(VERIFICATION_STAGE, END)
    return graph.compile()


def run_learning_agent(
    message: str,
    vector_store: VectorStore,
    chat_model: Any,
    memory_context: str = "",
    report_id: str | None = None,
) -> AgentState:
    app = build_graph(vector_store, chat_model)
    return app.invoke(
        {
            "message": message,
            "memory_context": memory_context,
            "report_id": report_id,
        }
    )


def format_context_chunk(chunk) -> str:
    parts = [f"来源：{chunk.source_path}", f"chunk：{chunk.chunk_id}"]
    if chunk.report_id:
        parts.append(f"report_id：{chunk.report_id}")
    if chunk.page_number is not None:
        parts.append(f"页码：第 {chunk.page_number} 页")
    parts.append(chunk.text)
    return "\n".join(parts)
