from fastapi.testclient import TestClient

from learning_agent.api.app import create_app
from learning_agent.config import Settings
from learning_agent.knowledge.retriever import InMemoryVectorStore


class Chunk:
    def __init__(self, content: str):
        self.content = content


class FakeChatModel:
    async def astream(self, prompt: str):
        for text in ["测试", "回答"]:
            yield Chunk(text)


class FailingChatModel:
    async def astream(self, prompt: str):
        if False:
            yield Chunk("")
        raise RuntimeError("secret authorization header")


def test_health_endpoint_reports_component_readiness():
    app = create_app(
        vector_store=InMemoryVectorStore(),
        chat_model=FakeChatModel(),
        chat_model_ready=True,
        embedding_model_ready=True,
        vector_store_ready=True,
        chat_model_name="deepseek-v4-flash",
    )
    response = TestClient(app).get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "chat_model_ready": True,
        "embedding_model_ready": True,
        "vector_store_ready": True,
        "chat_model": "deepseek-v4-flash",
    }


def test_injected_vector_store_defaults_to_ready():
    response = TestClient(create_app(vector_store=InMemoryVectorStore())).get("/health")

    assert response.json()["embedding_model_ready"] is True
    assert response.json()["vector_store_ready"] is True


def test_chat_stream_rejects_blank_message():
    app = create_app(vector_store=InMemoryVectorStore(), chat_model=FakeChatModel())
    client = TestClient(app)

    response = client.post("/chat/stream", json={"message": "   "})

    assert response.status_code == 422


def test_chat_stream_emits_ordered_sse_events_and_response_headers():
    app = create_app(
        vector_store=InMemoryVectorStore(),
        chat_model=FakeChatModel(),
        chat_model_ready=True,
        embedding_model_ready=True,
        vector_store_ready=True,
        chat_model_name="deepseek-v4-flash",
    )
    response = TestClient(app).post("/chat/stream", json={"message": "你好"})

    assert response.status_code == 200
    event_names = [
        line.removeprefix("event: ")
        for line in response.text.splitlines()
        if line.startswith("event: ")
    ]
    assert event_names == [
        "status",
        "status",
        "delta",
        "delta",
        "metadata",
        "status",
    ]
    assert '"stage":"completed"' in response.text
    assert '"model":"deepseek-v4-flash"' in response.text
    assert response.headers["cache-control"] == "no-cache"
    assert response.headers["x-accel-buffering"] == "no"


def test_chat_stream_without_model_returns_fixed_error_code(monkeypatch):
    settings = Settings(_env_file=None, deepseek_api_key="")
    monkeypatch.setattr("learning_agent.api.app.get_settings", lambda: settings)
    app = create_app(vector_store=InMemoryVectorStore())

    response = TestClient(app).post("/chat/stream", json={"message": "你好"})

    assert response.status_code == 200
    assert "event: error" in response.text
    assert '"code":"MODEL_NOT_CONFIGURED"' in response.text


def test_chat_stream_hides_model_failure_details():
    app = create_app(
        vector_store=InMemoryVectorStore(),
        chat_model=FailingChatModel(),
    )

    response = TestClient(app).post("/chat/stream", json={"message": "你好"})

    assert "event: error" in response.text
    assert '"code":"INTERNAL_ERROR"' in response.text
    assert "secret authorization header" not in response.text


def test_cors_allows_only_configured_frontend_contract():
    app = create_app(
        vector_store=InMemoryVectorStore(),
        chat_model=FakeChatModel(),
        frontend_origin="http://localhost:5173",
    )
    response = TestClient(app).options(
        "/chat/stream",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "Content-Type",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert {"GET", "POST", "OPTIONS"} <= {
        method.strip() for method in response.headers["access-control-allow-methods"].split(",")
    }
    assert "content-type" in response.headers["access-control-allow-headers"].lower()
    assert "access-control-allow-credentials" not in response.headers


def test_create_app_with_deepseek_key_builds_chat_model(monkeypatch):
    settings = Settings(_env_file=None, deepseek_api_key="test-key")
    fake_model = FakeChatModel()
    built_with = []

    monkeypatch.setattr("learning_agent.api.app.get_settings", lambda: settings)

    def fake_build_chat_model(actual_settings):
        built_with.append(actual_settings)
        return fake_model

    monkeypatch.setattr("learning_agent.api.app.build_chat_model", fake_build_chat_model)

    response = TestClient(
        create_app(vector_store=InMemoryVectorStore())
    ).get("/health")

    assert response.status_code == 200
    assert response.json()["chat_model_ready"] is True
    assert built_with == [settings]


def test_create_app_builds_production_vector_runtime(monkeypatch):
    settings = Settings(_env_file=None, deepseek_api_key="")
    fake_embeddings = object()
    milvus_calls = []

    class FakeMilvus:
        def __init__(self, **kwargs):
            milvus_calls.append(kwargs)

        def add_texts(self, texts, metadatas):
            pass

        def similarity_search_with_score(self, query, k):
            return []

    monkeypatch.setattr("learning_agent.api.app.get_settings", lambda: settings)
    monkeypatch.setattr("learning_agent.api.app.build_embeddings", lambda actual: fake_embeddings)
    monkeypatch.setattr("learning_agent.api.app.build_milvus_uri", lambda actual: "test.db")
    monkeypatch.setattr("langchain_community.vectorstores.milvus.Milvus", FakeMilvus)

    response = TestClient(create_app()).get("/health")

    assert response.json()["embedding_model_ready"] is True
    assert response.json()["vector_store_ready"] is True
    assert milvus_calls == [
        {
            "embedding_function": fake_embeddings,
            "collection_name": "learning_notes_bge_v1",
            "connection_args": {"uri": "test.db"},
            "auto_id": True,
        }
    ]


def test_create_app_falls_back_when_vector_runtime_fails(monkeypatch):
    settings = Settings(_env_file=None, deepseek_api_key="")
    monkeypatch.setattr("learning_agent.api.app.get_settings", lambda: settings)
    monkeypatch.setattr(
        "learning_agent.api.app.build_embeddings",
        lambda actual: (_ for _ in ()).throw(RuntimeError("embedding unavailable")),
    )

    app = create_app()
    client = TestClient(app)

    health = client.get("/health")
    index = client.post("/documents/index")

    assert health.json()["embedding_model_ready"] is False
    assert health.json()["vector_store_ready"] is False
    assert index.status_code == 503


def test_index_documents_reports_embedding_model(monkeypatch, tmp_path):
    knowledge_base = tmp_path / "knowledge_base"
    knowledge_base.mkdir()
    (knowledge_base / "agent.md").write_text("# Agent\n\nAgent notes.", encoding="utf-8")
    settings = Settings(
        _env_file=None,
        knowledge_base_dir=knowledge_base,
        embedding_model="BAAI/bge-small-zh-v1.5",
    )

    monkeypatch.setattr("learning_agent.api.app.get_settings", lambda: settings)

    app = create_app(vector_store=InMemoryVectorStore())
    client = TestClient(app)

    response = client.post("/documents/index")

    assert response.status_code == 200
    assert response.json()["embedding_model"] == "BAAI/bge-small-zh-v1.5"
