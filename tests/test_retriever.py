from learning_agent.knowledge.documents import DocumentChunk
from learning_agent.knowledge.retriever import InMemoryVectorStore, RetrievedChunk


def test_in_memory_vector_store_returns_matching_chunks():
    store = InMemoryVectorStore()
    store.add_chunks([DocumentChunk(text="LangGraph 用状态图编排 Agent", source_path="agent.md", chunk_id="agent.md:0")])

    results = store.search("LangGraph", limit=3)

    assert results == [
        RetrievedChunk(text="LangGraph 用状态图编排 Agent", source_path="agent.md", chunk_id="agent.md:0", score=1.0)
    ]
