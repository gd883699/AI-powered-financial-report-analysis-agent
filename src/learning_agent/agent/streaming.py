import asyncio
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any, TypedDict

from learning_agent.agent.memory import (
    SessionMemory,
    build_intermediate_reasoning_summary,
    build_memory_context,
)
from learning_agent.agent.graph import format_context_chunk, reading_stage, research_tools_stage, verification_stage
from learning_agent.agent.prompts import build_answer_prompt
from learning_agent.agent.state import AgentState
from learning_agent.knowledge.retriever import VectorStore


class StreamEvent(TypedDict):
    event: str
    data: dict[str, Any]


class ChatModelStreamError(RuntimeError):
    pass


def _event(name: str, data: dict[str, Any]) -> StreamEvent:
    return {"event": name, "data": data}


def _chunk_text(chunk: Any) -> str:
    content = chunk.content if hasattr(chunk, "content") else chunk
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict) and block.get("type") == "text" and "text" in block:
                parts.append(str(block["text"]))
        return "".join(parts)
    return str(content)


def _source_payload(state: AgentState) -> list[dict[str, Any]]:
    sources = []
    for chunk in state.get("retrieved_chunks", []):
        payload = {
            "path": chunk.source_path,
            "title": Path(chunk.source_path).stem,
            "chunk_id": chunk.chunk_id,
            "excerpt": chunk.text,
        }
        if chunk.report_id is not None:
            payload["report_id"] = chunk.report_id
        if chunk.page_number is not None:
            payload["page_number"] = chunk.page_number
        sources.append(payload)
    return sources


async def stream_learning_agent(
    message: str,
    vector_store: VectorStore,
    chat_model: Any,
    model_name: str,
    session_id: str | None = None,
    session_memory: SessionMemory | None = None,
    report_id: str | None = None,
) -> AsyncIterator[StreamEvent]:
    memory_context = ""
    if session_id and session_memory is not None:
        memory_context = build_memory_context(session_memory.load(session_id))

    state: AgentState = reading_stage(
        {"message": message, "memory_context": memory_context, "report_id": report_id}
    )
    yield _event("status", state["stage_events"][-1])

    state = await asyncio.to_thread(research_tools_stage, state, vector_store)
    yield _event("status", state["stage_events"][-1])

    context = "\n\n".join(format_context_chunk(chunk) for chunk in state.get("retrieved_chunks", []))
    tool_results = "\n\n".join(state.get("tool_answer_parts", []))
    prompt = build_answer_prompt(message, context, tool_results, memory_context)

    yield _event("status", {"stage": "generating", "message": "正在生成回答"})
    try:
        chunks = chat_model.astream(prompt).__aiter__()
    except Exception as exc:
        raise ChatModelStreamError("chat model stream failed") from exc

    answer_parts: list[str] = []
    while True:
        try:
            chunk = await anext(chunks)
        except StopAsyncIteration:
            break
        except Exception as exc:
            raise ChatModelStreamError("chat model stream failed") from exc

        text = _chunk_text(chunk)
        if text:
            answer_parts.append(text)
            yield _event("delta", {"text": text})

    state = verification_stage(state)
    if session_id and session_memory is not None:
        session_memory.append_turn(
            session_id,
            user_message=message,
            assistant_message="".join(answer_parts),
            intermediate_reasoning_summary=build_intermediate_reasoning_summary(state),
        )
    yield _event("status", state["stage_events"][-1])
    yield _event(
        "metadata",
        {
            "sources": _source_payload(state),
            "tools_used": state.get("tools_used", []),
            "stage_trace": state.get("stage_trace", []),
            "verification_status": state.get("verification_status", "not_required"),
            "unsupported_claims": state.get("unsupported_claims", []),
            "model": model_name,
        },
    )
    yield _event("status", {"stage": "completed", "message": "回答完成"})
