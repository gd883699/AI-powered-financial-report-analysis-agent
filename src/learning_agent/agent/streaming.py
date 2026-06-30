import asyncio
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any, TypedDict

from learning_agent.agent.graph import route_tools, run_tools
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


def _source_payload(state: AgentState) -> list[dict[str, str | None]]:
    return [
        {
            "path": chunk.source_path,
            "title": Path(chunk.source_path).stem,
            "chunk_id": chunk.chunk_id,
            "excerpt": chunk.text,
        }
        for chunk in state.get("retrieved_chunks", [])
    ]


async def stream_learning_agent(
    message: str,
    vector_store: VectorStore,
    chat_model: Any,
    model_name: str,
) -> AsyncIterator[StreamEvent]:
    yield _event("status", {"stage": "retrieving", "message": "正在检索知识库"})

    state: AgentState = route_tools({"message": message})
    selected = state.get("selected_tools", [])
    if any(tool != "search_learning_notes" for tool in selected):
        yield _event("status", {"stage": "running_tools", "message": "正在运行学习工具"})
    state = await asyncio.to_thread(run_tools, state, vector_store)

    context = "\n\n".join(
        f"来源：{chunk.source_path}\n{chunk.text}" for chunk in state.get("retrieved_chunks", [])
    )
    tool_results = "\n\n".join(state.get("tool_answer_parts", []))
    prompt = build_answer_prompt(message, context, tool_results)

    yield _event("status", {"stage": "generating", "message": "正在生成回答"})
    try:
        chunks = chat_model.astream(prompt).__aiter__()
    except Exception as exc:
        raise ChatModelStreamError("chat model stream failed") from exc

    while True:
        try:
            chunk = await anext(chunks)
        except StopAsyncIteration:
            break
        except Exception as exc:
            raise ChatModelStreamError("chat model stream failed") from exc

        text = _chunk_text(chunk)
        if text:
            yield _event("delta", {"text": text})

    yield _event(
        "metadata",
        {
            "sources": _source_payload(state),
            "tools_used": state.get("tools_used", []),
            "model": model_name,
        },
    )
    yield _event("status", {"stage": "completed", "message": "回答完成"})
