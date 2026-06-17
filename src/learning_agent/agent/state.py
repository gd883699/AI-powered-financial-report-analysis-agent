from typing import TypedDict

from learning_agent.knowledge.retriever import RetrievedChunk


class AgentState(TypedDict, total=False):
    message: str
    selected_tools: list[str]
    retrieved_chunks: list[RetrievedChunk]
    answer: str
    tools_used: list[str]
    tool_answer_parts: list[str]
