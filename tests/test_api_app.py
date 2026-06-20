from fastapi.testclient import TestClient

from learning_agent.api.app import create_app
from learning_agent.config import Settings
from learning_agent.knowledge.retriever import InMemoryVectorStore


class FakeChatModel:
    def invoke(self, prompt: str):
        class Response:
            content = "测试回答"

        return Response()


def test_health_endpoint_reports_ready_state():
    app = create_app(vector_store=InMemoryVectorStore(), chat_model=FakeChatModel(), has_api_key=True)
    client = TestClient(app)

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["has_chat_api_key"] is True


def test_chat_stream_rejects_blank_message():
    app = create_app(vector_store=InMemoryVectorStore(), chat_model=FakeChatModel(), has_api_key=True)
    client = TestClient(app)

    response = client.post("/chat/stream", json={"message": "   "})

    assert response.status_code == 422


def test_create_app_with_deepseek_key_builds_chat_model(monkeypatch):
    settings = Settings(_env_file=None, deepseek_api_key="test-key")
    fake_model = FakeChatModel()
    built_with = []

    monkeypatch.setattr("learning_agent.api.app.get_settings", lambda: settings)

    def fake_build_chat_model(actual_settings):
        built_with.append(actual_settings)
        return fake_model

    monkeypatch.setattr("learning_agent.api.app.build_chat_model", fake_build_chat_model)

    app = create_app()
    client = TestClient(app)

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["has_chat_api_key"] is True
    assert built_with == [settings]
