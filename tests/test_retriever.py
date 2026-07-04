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


def test_in_memory_vector_store_replaces_chunks_for_same_report():
    store = InMemoryVectorStore()
    chunk = DocumentChunk(text="Revenue increased", source_path="annual.md", chunk_id="annual.md:0")

    store.add_chunks([chunk], report_id="rpt-2025", company="ACME", year=2025)
    store.add_chunks([chunk], report_id="rpt-2025", company="ACME", year=2025)

    results = store.search("Revenue", limit=10, report_id="rpt-2025")
    assert len(results) == 1
    assert results[0].report_id == "rpt-2025"
    assert results[0].company == "ACME"
    assert results[0].year == 2025


def test_in_memory_vector_store_filters_report_metadata():
    store = InMemoryVectorStore()
    store.add_chunks(
        [DocumentChunk(text="Revenue increased", source_path="annual.md", chunk_id="annual.md:0")],
        report_id="rpt-2024",
        company="ACME",
        year=2024,
    )
    store.add_chunks(
        [DocumentChunk(text="Revenue declined", source_path="annual.md", chunk_id="annual.md:0")],
        report_id="rpt-2025",
        company="ACME",
        year=2025,
    )

    results = store.search("Revenue", limit=10, company="ACME", year=2025)
    assert [result.report_id for result in results] == ["rpt-2025"]
    assert "declined" in results[0].text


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


def test_milvus_vector_store_pushes_report_filter_to_similarity_search():
    calls = []

    class RawStore:
        def similarity_search_with_score(self, *args, **kwargs):
            calls.append((args, kwargs))
            return []

    store = MilvusVectorStore(RawStore())

    assert store.search("Revenue", limit=2, report_id="rpt-2025") == []
    assert calls == [
        (
            ("Revenue",),
            {"k": 2, "expr": 'report_id == "rpt-2025"'},
        )
    ]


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

        def delete(self, **kwargs):
            calls.append(("delete", kwargs))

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
                            "report_id": "rpt-2025",
                            "company": "ACME",
                            "year": 2025,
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
        [DocumentChunk(text="LangGraph 用状态图编排 Agent", source_path="agent.md", chunk_id="agent.md:0")],
        report_id="rpt-2025",
        company="ACME",
        year=2025,
    )

    results = store.search("LangGraph", limit=2, report_id="rpt-2025")

    assert results == [
        RetrievedChunk(
            text="LangGraph 用状态图编排 Agent",
            source_path="agent.md",
            chunk_id="agent.md:0",
            score=0.91,
            report_id="rpt-2025",
            company="ACME",
            year=2025,
        )
    ]
    assert calls[1][0] == "create_collection"
    assert calls[2] == (
        "delete",
        {
            "collection_name": "learning_notes",
            "filter": 'report_id == "rpt-2025"',
        },
    )
    assert calls[3][0] == "insert"
    inserted = calls[3][1]["data"][0]
    assert inserted["chunk_key"]
    assert inserted["report_id"] == "rpt-2025"
    assert inserted["company"] == "ACME"
    assert inserted["year"] == 2025
    assert calls[-1] == (
        "search",
        {
            "collection_name": "learning_notes",
            "data": [[0.1, 0.2, 0.3]],
            "limit": 2,
            "filter": 'report_id == "rpt-2025"',
            "output_fields": ["text", "source_path", "chunk_id", "report_id", "company", "year"],
        },
    )


def test_milvus_client_vector_store_filters_company_and_year():
    calls = []

    class FakeClient:
        def has_collection(self, collection_name):
            return True

        def search(self, **kwargs):
            calls.append(("search", kwargs))
            return [[]]

    class FakeEmbeddings:
        def embed_query(self, text):
            return [0.1, 0.2, 0.3]

    store = MilvusClientVectorStore(FakeClient(), "learning_notes", FakeEmbeddings())

    store.search("Revenue", company="ACME", year=2025)

    assert calls == [
        (
            "search",
            {
                "collection_name": "learning_notes",
                "data": [[0.1, 0.2, 0.3]],
                "limit": 4,
                "filter": 'company == "ACME" and year == 2025',
                "output_fields": ["text", "source_path", "chunk_id", "report_id", "company", "year"],
            },
        )
    ]


def test_milvus_client_vector_store_loads_collection_before_search_when_supported():
    calls = []

    class FakeClient:
        def has_collection(self, collection_name):
            calls.append(("has_collection", collection_name))
            return True

        def load_collection(self, **kwargs):
            calls.append(("load_collection", kwargs))

        def search(self, **kwargs):
            calls.append(("search", kwargs))
            return [[]]

    class FakeEmbeddings:
        def embed_query(self, text):
            return [0.1, 0.2, 0.3]

    store = MilvusClientVectorStore(FakeClient(), "learning_notes", FakeEmbeddings())

    assert store.search("Revenue", report_id="rpt-2025") == []

    assert calls == [
        ("has_collection", "learning_notes"),
        ("load_collection", {"collection_name": "learning_notes"}),
        (
            "search",
            {
                "collection_name": "learning_notes",
                "data": [[0.1, 0.2, 0.3]],
                "limit": 4,
                "filter": 'report_id == "rpt-2025"',
                "output_fields": ["text", "source_path", "chunk_id", "report_id", "company", "year"],
            },
        ),
    ]


def test_milvus_client_vector_store_creates_report_metadata_schema():
    calls = []

    class FakeSchema:
        def add_field(self, **kwargs):
            calls.append(("add_field", kwargs))

    class FakeIndexParams:
        def add_index(self, **kwargs):
            calls.append(("add_index", kwargs))

    class FakeClient:
        def has_collection(self, collection_name):
            calls.append(("has_collection", collection_name))
            return False

        def create_schema(self, **kwargs):
            calls.append(("create_schema", kwargs))
            return FakeSchema()

        def prepare_index_params(self):
            calls.append(("prepare_index_params", {}))
            return FakeIndexParams()

        def create_collection(self, **kwargs):
            calls.append(("create_collection", kwargs))

    class FakeEmbeddings:
        def embed_query(self, text):
            return [0.1, 0.2, 0.3]

    store = MilvusClientVectorStore(FakeClient(), "learning_notes", FakeEmbeddings())

    store._ensure_collection(3)

    field_names = [call[1]["field_name"] for call in calls if call[0] == "add_field"]
    assert field_names == ["chunk_key", "vector", "text", "source_path", "chunk_id", "report_id", "company", "year"]
    create_collection_calls = [call for call in calls if call[0] == "create_collection"]
    assert create_collection_calls[-1][1]["collection_name"] == "learning_notes"


def test_milvus_client_vector_store_legacy_schema_fallback():
    calls = []

    class FakeClient:
        def has_collection(self, collection_name):
            calls.append(("has_collection", collection_name))
            return False

        def create_collection(self, **kwargs):
            calls.append(("create_collection", kwargs))

    store = MilvusClientVectorStore(FakeClient(), "learning_notes", object())

    store._ensure_collection(3)

    assert calls == [
        ("has_collection", "learning_notes"),
        (
            "create_collection",
            {
                "collection_name": "learning_notes",
                "dimension": 3,
                "metric_type": "COSINE",
                "auto_id": True,
            },
        ),
    ]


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
