from learning_agent.agent.graph import run_learning_agent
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


def test_run_learning_agent_includes_tool_outputs_in_prompt():
    store = InMemoryVectorStore()
    model = RecordingChatModel()

    result = run_learning_agent("帮我制定 7 天 LangGraph 学习计划", store, model)

    assert result["tools_used"] == ["search_learning_notes", "create_study_plan"]
    assert "工具执行结果" in model.prompt
    assert "第 1 天" in model.prompt
