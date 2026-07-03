import asyncio

import pytest
from langchain_core.messages import AIMessageChunk

from learning_agent.agent.graph import research_tools_stage
from learning_agent.agent.streaming import ChatModelStreamError, stream_learning_agent
from learning_agent.knowledge.documents import DocumentChunk
from learning_agent.knowledge.retriever import InMemoryVectorStore


class FakeStreamingChatModel:
    def __init__(self, chunks: list[object] | None = None, expected_prompt: str | None = None):
        self.chunks = chunks or [
            AIMessageChunk(content="这是"),
            AIMessageChunk(content="流式"),
            AIMessageChunk(content="回答"),
        ]
        self.expected_prompt = expected_prompt

    async def astream(self, prompt: str):
        if self.expected_prompt is not None:
            assert self.expected_prompt in prompt
        for chunk in self.chunks:
            yield chunk


class CancellingChatModel:
    async def astream(self, prompt: str):
        if False:
            yield AIMessageChunk(content="")
        raise asyncio.CancelledError


class FailingChatModel:
    async def astream(self, prompt: str):
        if False:
            yield AIMessageChunk(content="")
        raise RuntimeError("model stream failed")


class FailingVectorStore:
    def search(self, query: str, limit: int = 4):
        raise RuntimeError("vector search failed")


class InvalidChunk:
    @property
    def content(self):
        raise RuntimeError("chunk parsing failed")


def collect_events(generator):
    async def collect():
        return [event async for event in generator]

    return asyncio.run(collect())


def test_stream_learning_agent_emits_status_deltas_and_metadata():
    store = InMemoryVectorStore()
    store.add_chunks(
        [
            DocumentChunk(
                text="LangGraph 使用状态图编排 Agent。",
                source_path="knowledge_base/agent.md",
                chunk_id="agent.md:0",
            )
        ]
    )

    events = collect_events(
        stream_learning_agent(
            "根据我的笔记解释 LangGraph",
            store,
            FakeStreamingChatModel(expected_prompt="LangGraph 使用状态图编排 Agent。"),
            model_name="deepseek-v4-flash",
        )
    )

    assert [event["event"] for event in events] == [
        "status",
        "status",
        "status",
        "delta",
        "delta",
        "delta",
        "status",
        "metadata",
        "status",
    ]
    assert [event["data"]["stage"] for event in events if event["event"] == "status"] == [
        "reading",
        "research",
        "generating",
        "verification",
        "completed",
    ]
    assert [event["data"] for event in events[3:6]] == [
        {"text": "这是"},
        {"text": "流式"},
        {"text": "回答"},
    ]
    assert events[-2]["data"] == {
        "sources": [
            {
                "path": "knowledge_base/agent.md",
                "title": "agent",
                "chunk_id": "agent.md:0",
                "excerpt": "LangGraph 使用状态图编排 Agent。",
            }
        ],
        "tools_used": ["search_learning_notes"],
        "stage_trace": ["reading", "research", "verification"],
        "verification_status": "supported",
        "unsupported_claims": [],
        "model": "deepseek-v4-flash",
    }
    assert events[-1]["data"] == {"stage": "completed", "message": "回答完成"}


def test_stream_learning_agent_scopes_retrieval_to_report_id_and_returns_page_sources():
    store = InMemoryVectorStore()
    store.add_chunks(
        [
            DocumentChunk(
                text="2024 年报显示收入为 80 亿元。",
                source_path="reports/acme-2024.pdf",
                chunk_id="reports/acme-2024.pdf:page-8:chunk-0",
            )
        ],
        report_id="rpt-2024",
    )
    store.add_chunks(
        [
            DocumentChunk(
                text="2025 年报显示收入为 120 亿元。",
                source_path="reports/acme-2025.pdf",
                chunk_id="reports/acme-2025.pdf:page-12:chunk-0",
            )
        ],
        report_id="rpt-2025",
    )

    events = collect_events(
        stream_learning_agent(
            "收入是多少？",
            store,
            FakeStreamingChatModel(expected_prompt="第 12 页"),
            model_name="deepseek-v4-flash",
            report_id="rpt-2025",
        )
    )

    metadata = events[-2]["data"]
    assert metadata["tools_used"] == ["search_learning_notes"]
    assert metadata["sources"] == [
        {
            "path": "reports/acme-2025.pdf",
            "title": "acme-2025",
            "chunk_id": "reports/acme-2025.pdf:page-12:chunk-0",
            "excerpt": "2025 年报显示收入为 120 亿元。",
            "report_id": "rpt-2025",
            "page_number": 12,
        }
    ]
    assert "2024 年报" not in metadata["sources"][0]["excerpt"]


def test_stream_learning_agent_reports_running_tools_for_study_plan():
    events = collect_events(
        stream_learning_agent(
            "帮我制定 7 天学习计划",
            InMemoryVectorStore(),
            FakeStreamingChatModel(),
            model_name="deepseek-v4-flash",
        )
    )

    assert [event["data"]["stage"] for event in events if event["event"] == "status"] == [
        "reading",
        "research",
        "generating",
        "verification",
        "completed",
    ]
    assert events[-2]["data"]["tools_used"] == ["search_learning_notes", "create_study_plan"]


def test_stream_learning_agent_reports_empty_sources_without_retrieval():
    events = collect_events(
        stream_learning_agent(
            "你好",
            InMemoryVectorStore(),
            FakeStreamingChatModel(),
            model_name="deepseek-v4-flash",
        )
    )

    assert events[-2]["event"] == "metadata"
    assert events[-2]["data"]["sources"] == []
    assert events[-2]["data"]["tools_used"] == []
    assert events[-2]["data"]["verification_status"] == "not_required"
    assert events[-2]["data"]["unsupported_claims"] == []


def test_stream_learning_agent_marks_unsupported_claims_after_verification():
    events = collect_events(
        stream_learning_agent(
            "根据我的笔记解释 LangGraph",
            InMemoryVectorStore(),
            FakeStreamingChatModel(),
            model_name="deepseek-v4-flash",
        )
    )

    assert [event["data"]["stage"] for event in events if event["event"] == "status"] == [
        "reading",
        "research",
        "generating",
        "verification",
        "completed",
    ]
    assert events[-2]["data"]["verification_status"] == "unsupported"
    assert events[-2]["data"]["unsupported_claims"] == [
        {
            "claim": "根据我的笔记解释 LangGraph",
            "reason": "回答需要知识库依据，但检索未返回可引用来源。",
        }
    ]


def test_stream_learning_agent_skips_empty_chunk_content():
    model = FakeStreamingChatModel(
        chunks=[
            AIMessageChunk(content="开始"),
            AIMessageChunk(content=""),
            "",
            AIMessageChunk(content="结束"),
        ]
    )

    events = collect_events(
        stream_learning_agent(
            "你好",
            InMemoryVectorStore(),
            model,
            model_name="deepseek-v4-flash",
        )
    )

    assert [event["data"]["text"] for event in events if event["event"] == "delta"] == ["开始", "结束"]


def test_stream_learning_agent_extracts_text_from_content_blocks():
    model = FakeStreamingChatModel(
        chunks=[
            AIMessageChunk(
                content=[
                    {"type": "text", "text": "你好"},
                    {"type": "image_url", "image_url": "https://example.com/image.png"},
                ]
            )
        ]
    )

    events = collect_events(
        stream_learning_agent(
            "你好",
            InMemoryVectorStore(),
            model,
            model_name="deepseek-v4-flash",
        )
    )

    deltas = [event["data"]["text"] for event in events if event["event"] == "delta"]
    assert deltas == ["你好"]
    assert all(isinstance(text, str) for text in deltas)


def test_stream_learning_agent_preserves_string_content_blocks():
    model = FakeStreamingChatModel(chunks=[AIMessageChunk(content=["hello"])])

    events = collect_events(
        stream_learning_agent(
            "你好",
            InMemoryVectorStore(),
            model,
            model_name="deepseek-v4-flash",
        )
    )

    assert [event["data"]["text"] for event in events if event["event"] == "delta"] == ["hello"]


def test_stream_learning_agent_combines_string_and_text_content_blocks():
    model = FakeStreamingChatModel(
        chunks=[AIMessageChunk(content=["a", {"type": "text", "text": "b"}])]
    )

    events = collect_events(
        stream_learning_agent(
            "你好",
            InMemoryVectorStore(),
            model,
            model_name="deepseek-v4-flash",
        )
    )

    assert [event["data"]["text"] for event in events if event["event"] == "delta"] == ["ab"]


def test_stream_learning_agent_runs_sync_tools_with_to_thread(monkeypatch):
    calls = []

    async def recording_to_thread(function, *args):
        calls.append((function, args))
        return function(*args)

    monkeypatch.setattr(asyncio, "to_thread", recording_to_thread)

    collect_events(
        stream_learning_agent(
            "根据我的笔记解释 LangGraph",
            InMemoryVectorStore(),
            FakeStreamingChatModel(),
            model_name="deepseek-v4-flash",
        )
    )

    assert len(calls) == 1
    assert calls[0][0] is research_tools_stage


def test_stream_learning_agent_propagates_cancellation():
    with pytest.raises(asyncio.CancelledError):
        collect_events(
            stream_learning_agent(
                "你好",
                InMemoryVectorStore(),
                CancellingChatModel(),
                model_name="deepseek-v4-flash",
            )
        )


def test_stream_learning_agent_wraps_chat_model_stream_failure():
    with pytest.raises(ChatModelStreamError):
        collect_events(
            stream_learning_agent(
                "你好",
                InMemoryVectorStore(),
                FailingChatModel(),
                model_name="deepseek-v4-flash",
            )
        )


def test_stream_learning_agent_does_not_wrap_retrieval_failure():
    with pytest.raises(RuntimeError, match="vector search failed") as exc_info:
        collect_events(
            stream_learning_agent(
                "根据我的笔记解释 LangGraph",
                FailingVectorStore(),
                FakeStreamingChatModel(),
                model_name="deepseek-v4-flash",
            )
        )

    assert not isinstance(exc_info.value, ChatModelStreamError)


def test_stream_learning_agent_does_not_wrap_chunk_processing_failure():
    model = FakeStreamingChatModel(chunks=[InvalidChunk()])

    with pytest.raises(RuntimeError, match="chunk parsing failed") as exc_info:
        collect_events(
            stream_learning_agent(
                "你好",
                InMemoryVectorStore(),
                model,
                model_name="deepseek-v4-flash",
            )
        )

    assert not isinstance(exc_info.value, ChatModelStreamError)
