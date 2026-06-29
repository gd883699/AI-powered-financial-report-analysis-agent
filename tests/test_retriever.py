from learning_agent.knowledge.documents import DocumentChunk
from learning_agent.knowledge.retriever import (
    InMemoryVectorStore,
    MilvusClientVectorStore,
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


def test_milvus_client_vector_store_indexes_and_searches_chunks():
    calls = []

    class FakeClient:
        def __init__(self):
            self.collection_ready = False

        def has_collection(self, collection_name):
            calls.append(("has_collection", collection_name))
            return self.collection_ready

        def create_collection(self, **kwargs):
            calls.append(("create_collection", kwargs))
            self.collection_ready = True

        def insert(self, **kwargs):
            calls.append(("insert", kwargs))

        def search(self, **kwargs):
            calls.append(("search", kwargs))
            return [
                [
                    {
                        "distance": 0.91,
                        "entity": {
                            "text": "LangGraph 用状态图编排 Agent",
                            "source_path": "agent.md",
                            "chunk_id": "agent.md:0",
                        },
                    }
                ]
            ]

    class FakeEmbeddings:
        def embed_documents(self, texts):
            return [[0.1, 0.2, 0.3] for _ in texts]

        def embed_query(self, text):
            return [0.1, 0.2, 0.3]

    store = MilvusClientVectorStore(FakeClient(), "learning_notes", FakeEmbeddings())
    store.add_chunks(
        [DocumentChunk(text="LangGraph 用状态图编排 Agent", source_path="agent.md", chunk_id="agent.md:0")]
    )

    results = store.search("LangGraph", limit=2)

    assert results == [
        RetrievedChunk(
            text="LangGraph 用状态图编排 Agent",
            source_path="agent.md",
            chunk_id="agent.md:0",
            score=0.91,
        )
    ]
    assert calls[1] == (
        "create_collection",
        {
            "collection_name": "learning_notes",
            "dimension": 3,
            "metric_type": "COSINE",
            "auto_id": True,
        },
    )
    assert calls[2][0] == "insert"
    assert calls[-1] == (
        "search",
        {
            "collection_name": "learning_notes",
            "data": [[0.1, 0.2, 0.3]],
            "limit": 2,
            "output_fields": ["text", "source_path", "chunk_id"],
        },
    )


def test_milvus_client_vector_store_closes_client():
    class FakeClient:
        def __init__(self):
            self.close_calls = 0

        def close(self):
            self.close_calls += 1

    client = FakeClient()
    store = MilvusClientVectorStore(client, "learning_notes", object())

    store.close()

    assert client.close_calls == 1
