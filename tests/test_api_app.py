from fastapi.testclient import TestClient

from learning_agent.api.app import create_app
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
    assert response.json()["has_openai_api_key"] is True


def test_chat_stream_rejects_blank_message():
    app = create_app(vector_store=InMemoryVectorStore(), chat_model=FakeChatModel(), has_api_key=True)
    client = TestClient(app)

    response = client.post("/chat/stream", json={"message": "   "})

    assert response.status_code == 422
