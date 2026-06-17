from learning_agent.agent.graph import run_learning_agent
from learning_agent.knowledge.documents import DocumentChunk
from learning_agent.knowledge.retriever import InMemoryVectorStore


class FakeChatModel:
    def invoke(self, prompt: str):
        class Response:
            content = "这是基于知识库的回答。来源：agent.md"

        return Response()


def test_run_learning_agent_uses_retrieval_context():
    store = InMemoryVectorStore()
    store.add_chunks([DocumentChunk(text="LangGraph 使用状态图编排 Agent。", source_path="agent.md", chunk_id="agent.md:0")])

    result = run_learning_agent("根据我的笔记解释 LangGraph", store, FakeChatModel())

    assert result["answer"] == "这是基于知识库的回答。来源：agent.md"
    assert result["tools_used"] == ["search_learning_notes"]
    assert result["retrieved_chunks"][0].source_path == "agent.md"
