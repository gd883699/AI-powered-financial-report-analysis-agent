import re
from typing import Any

from langgraph.graph import END, StateGraph

from learning_agent.agent.prompts import build_answer_prompt
from learning_agent.agent.state import AgentState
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


def route_tools(state: AgentState) -> AgentState:
    return {**state, "selected_tools": choose_tools(state["message"])}


def run_tools(state: AgentState, vector_store: VectorStore) -> AgentState:
    selected = state.get("selected_tools", [])
    retrieved_chunks = []
    tools_used = []
    answer_parts = []

    if "search_learning_notes" in selected:
        retrieved_chunks = search_learning_notes(state["message"], vector_store)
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


def _answer(state: AgentState, chat_model: Any) -> AgentState:
    chunks = state.get("retrieved_chunks", [])
    context = "\n\n".join(f"来源：{chunk.source_path}\n{chunk.text}" for chunk in chunks)
    tool_results = "\n\n".join(state.get("tool_answer_parts", []))
    prompt = build_answer_prompt(state["message"], context, tool_results)
    response = chat_model.invoke(prompt)
    content = response.content if hasattr(response, "content") else str(response)
    return {**state, "answer": content}


def build_graph(vector_store: VectorStore, chat_model: Any):
    graph = StateGraph(AgentState)
    graph.add_node("route_tools", route_tools)
    graph.add_node("run_tools", lambda state: run_tools(state, vector_store))
    graph.add_node("answer", lambda state: _answer(state, chat_model))
    graph.set_entry_point("route_tools")
    graph.add_edge("route_tools", "run_tools")
    graph.add_edge("run_tools", "answer")
    graph.add_edge("answer", END)
    return graph.compile()


def run_learning_agent(message: str, vector_store: VectorStore, chat_model: Any) -> AgentState:
    app = build_graph(vector_store, chat_model)
    return app.invoke({"message": message})
