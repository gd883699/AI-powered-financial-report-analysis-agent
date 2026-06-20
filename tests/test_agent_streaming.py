import asyncio

from learning_agent.agent.streaming import stream_learning_agent
from learning_agent.knowledge.documents import DocumentChunk
from learning_agent.knowledge.retriever import InMemoryVectorStore


class Chunk:
    def __init__(self, content: str):
        self.content = content


class FakeStreamingChatModel:
    def __init__(self, chunks: list[object] | None = None, expected_prompt: str | None = None):
        self.chunks = chunks or [Chunk("这是"), Chunk("流式"), Chunk("回答")]
        self.expected_prompt = expected_prompt

    async def astream(self, prompt: str):
        if self.expected_prompt is not None:
            assert self.expected_prompt in prompt
        for chunk in self.chunks:
            yield chunk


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
        "delta",
        "delta",
        "delta",
        "metadata",
        "status",
    ]
    assert events[0]["data"] == {"stage": "retrieving", "message": "正在检索知识库"}
    assert events[1]["data"] == {"stage": "generating", "message": "正在生成回答"}
    assert [event["data"] for event in events[2:5]] == [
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
        "model": "deepseek-v4-flash",
    }
    assert events[-1]["data"] == {"stage": "completed", "message": "回答完成"}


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
        "retrieving",
        "running_tools",
        "generating",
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


def test_stream_learning_agent_skips_empty_chunk_content():
    model = FakeStreamingChatModel(chunks=[Chunk("开始"), Chunk(""), "", Chunk("结束")])

    events = collect_events(
        stream_learning_agent(
            "你好",
            InMemoryVectorStore(),
            model,
            model_name="deepseek-v4-flash",
        )
    )

    assert [event["data"]["text"] for event in events if event["event"] == "delta"] == ["开始", "结束"]
