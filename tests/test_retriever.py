from learning_agent.knowledge.documents import DocumentChunk
from learning_agent.knowledge.retriever import (
    InMemoryVectorStore,
    MilvusVectorStore,
    RetrievedChunk,
)


def test_in_memory_vector_store_returns_matching_chunks():
    store = InMemoryVectorStore()
    store.add_chunks([DocumentChunk(text="LangGraph 用状态图编排 Agent", source_path="agent.md", chunk_id="agent.md:0")])

    results = store.search("LangGraph", limit=3)

    assert results == [
        RetrievedChunk(text="LangGraph 用状态图编排 Agent", source_path="agent.md", chunk_id="agent.md:0", score=1.0)
    ]


def test_milvus_vector_store_closes_underlying_store():
    class ClosableStore:
        def __init__(self):
            self.close_calls = 0

        def close(self):
            self.close_calls += 1

    raw_store = ClosableStore()
    store = MilvusVectorStore(raw_store)

    store.close()

    assert raw_store.close_calls == 1


def test_milvus_vector_store_disconnects_when_close_is_unavailable():
    class DisconnectableStore:
        def __init__(self):
            self.disconnect_calls = 0

        def disconnect(self):
            self.disconnect_calls += 1

    raw_store = DisconnectableStore()
    store = MilvusVectorStore(raw_store)

    store.close()

    assert raw_store.disconnect_calls == 1


def test_milvus_vector_store_close_is_optional():
    MilvusVectorStore(object()).close()
