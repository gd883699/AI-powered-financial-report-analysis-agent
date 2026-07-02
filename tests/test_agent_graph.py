from learning_agent.agent.graph import run_learning_agent, run_tools
from learning_agent.knowledge.documents import DocumentChunk
from learning_agent.knowledge.retriever import InMemoryVectorStore


class FakeChatModel:
    def invoke(self, prompt: str):
        class Response:
            content = "这是基于知识库的回答。来源：agent.md"

        return Response()


class RecordingChatModel:
    def __init__(self) -> None:
        self.prompt = ""

    def invoke(self, prompt: str):
        self.prompt = prompt

        class Response:
            content = "已生成学习计划"

        return Response()


def test_run_learning_agent_uses_retrieval_context():
    store = InMemoryVectorStore()
    store.add_chunks([DocumentChunk(text="LangGraph 使用状态图编排 Agent。", source_path="agent.md", chunk_id="agent.md:0")])

    result = run_learning_agent("根据我的笔记解释 LangGraph", store, FakeChatModel())

    assert result["answer"] == "这是基于知识库的回答。来源：agent.md"
    assert result["tools_used"] == ["search_learning_notes"]
    assert result["retrieved_chunks"][0].source_path == "agent.md"
    assert result["stage_trace"] == ["reading", "research", "verification"]
    assert result["current_stage"] == "verification"
    assert result["unsupported_claims"] == []


def test_run_learning_agent_includes_tool_outputs_in_prompt():
    store = InMemoryVectorStore()
    model = RecordingChatModel()

    result = run_learning_agent("帮我制定 7 天 LangGraph 学习计划", store, model)

    assert result["tools_used"] == ["search_learning_notes", "create_study_plan"]
    assert "工具执行结果" in model.prompt
    assert "第 1 天" in model.prompt


def test_run_learning_agent_marks_unsupported_claims_when_required_context_is_missing():
    store = InMemoryVectorStore()

    result = run_learning_agent("根据我的笔记解释 LangGraph", store, FakeChatModel())

    assert result["stage_trace"] == ["reading", "research", "verification"]
    assert result["verification_status"] == "unsupported"
    assert result["unsupported_claims"] == [
        {
            "claim": "根据我的笔记解释 LangGraph",
            "reason": "回答需要知识库依据，但检索未返回可引用来源。",
        }
    ]


def test_run_tools_calculates_expression_embedded_in_question():
    result = run_tools(
        {"message": "1+1 等于多少", "selected_tools": ["calculate"]},
        InMemoryVectorStore(),
    )

    assert result["tools_used"] == ["calculate"]
    assert result["tool_answer_parts"] == ["2"]
