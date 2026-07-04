import asyncio
import logging
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi.testclient import TestClient

from learning_agent.api.app import create_app
from learning_agent.config import Settings
from learning_agent.agent.memory import DisabledSessionMemory, InMemorySessionMemory
from learning_agent.knowledge.documents import DocumentChunk
from learning_agent.knowledge.retriever import InMemoryVectorStore

FIXTURES_DIR = Path(__file__).parent / "fixtures"


class Chunk:
    def __init__(self, content: str):
        self.content = content


class FakeChatModel:
    async def astream(self, prompt: str):
        for text in ["测试", "回答"]:
            yield Chunk(text)


class FakeReportAnalysisChatModel(FakeChatModel):
    def invoke(self, prompt: str):
        class Response:
            def __init__(self, content: str) -> None:
                self.content = content

        if "FinancialMetric" in prompt:
            return Response(
                """[
                  {
                    "name": "Operating revenue",
                    "value": "1250.30",
                    "period": "2025",
                    "source_page": 1,
                    "source_chunk_id": "sample-annual-report.pdf:page-1:chunk-0"
                  }
                ]"""
            )
        return Response(
            """{
              "risks": [
                {
                  "risk_type": "financial",
                  "description": "Operating cash flow declined, creating liquidity pressure.",
                  "severity": "high",
                  "evidence": {
                    "chunk": "sample-annual-report.pdf:page-2:chunk-0",
                    "page": 2,
                    "excerpt": "Cash flow pressure increased during the reporting period."
                  }
                }
              ]
            }"""
        )


class EmptyRiskReportAnalysisChatModel(FakeReportAnalysisChatModel):
    def invoke(self, prompt: str):
        class Response:
            def __init__(self, content: str) -> None:
                self.content = content

        if "FinancialMetric" in prompt:
            return super().invoke(prompt)
        return Response('{"risks":[]}')


class RecordingStreamingChatModel:
    def __init__(self):
        self.prompts = []
        self.calls = 0

    async def astream(self, prompt: str):
        self.prompts.append(prompt)
        self.calls += 1
        yield Chunk(f"回答{self.calls}")


class FailingChatModel:
    async def astream(self, prompt: str):
        if False:
            yield Chunk("")
        raise RuntimeError("secret authorization header")


class FakeHttpError(Exception):
    def __init__(self, status_code: int, message: str):
        super().__init__(message)
        self.status_code = status_code


class AuthFailingChatModel:
    async def astream(self, prompt: str):
        if False:
            yield Chunk("")
        raise FakeHttpError(401, "provider rejected the request")


class FailingVectorStore:
    def add_chunks(self, chunks):
        pass

    def search(self, query: str, limit: int = 4):
        raise RuntimeError("secret vector search failure")


class ClosableVectorStore(InMemoryVectorStore):
    def __init__(self):
        super().__init__()
        self.close_calls = 0

    def close(self):
        self.close_calls += 1


class ClosableChatModel(FakeChatModel):
    def __init__(self):
        self.close_calls = 0

    def close(self):
        self.close_calls += 1


class AsyncClosableChatModel(FakeChatModel):
    def __init__(self):
        self.aclose_calls = 0

    async def aclose(self):
        self.aclose_calls += 1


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


def test_parse_report_pdf_returns_chunks_with_page_numbers_and_metadata():
    app = create_app(vector_store=InMemoryVectorStore(), chat_model=FakeChatModel())
    pdf_path = FIXTURES_DIR / "sample-annual-report.pdf"

    with pdf_path.open("rb") as file:
        response = TestClient(app).post(
            "/reports/pdf/parse",
            files={"file": ("sample-annual-report.pdf", file, "application/pdf")},
        )

    assert response.status_code == 200
    payload = response.json()
    assert payload["metadata"] == {
        "title": "Example Technology Co Ltd 2025 Annual Report",
        "company_name": "Example Technology Co Ltd",
        "year": 2025,
        "source_path": "sample-annual-report.pdf",
        "page_count": 2,
    }
    assert payload["chunks"]
    assert {chunk["page_number"] for chunk in payload["chunks"]} == {1, 2}
    assert payload["chunks"][0]["chunk_id"] == "sample-annual-report.pdf:page-1:chunk-0"
    assert any("Operating revenue" in chunk["text"] for chunk in payload["chunks"])


def test_parse_report_pdf_returns_clear_error_for_broken_pdf():
    app = create_app(vector_store=InMemoryVectorStore(), chat_model=FakeChatModel())
    pdf_path = FIXTURES_DIR / "broken-report.pdf"

    with pdf_path.open("rb") as file:
        response = TestClient(app).post(
            "/reports/pdf/parse",
            files={"file": ("broken-report.pdf", file, "application/pdf")},
        )

    assert response.status_code == 400
    assert response.json() == {"detail": "Unable to read PDF: broken-report.pdf"}


def test_analyze_report_pdf_indexes_chunks_and_returns_metrics_and_risks():
    store = InMemoryVectorStore()
    app = create_app(vector_store=store, chat_model=FakeReportAnalysisChatModel())
    pdf_path = FIXTURES_DIR / "sample-annual-report.pdf"

    with pdf_path.open("rb") as file:
        response = TestClient(app).post(
            "/reports/pdf/analyze",
            files={"file": ("sample-annual-report.pdf", file, "application/pdf")},
        )

    assert response.status_code == 200
    payload = response.json()
    assert payload["report_id"] == "sample-annual-report-pdf-2025"
    assert payload["metadata"]["company_name"] == "Example Technology Co Ltd"
    assert payload["chunks"]
    assert payload["metrics"]
    assert payload["metrics"][0]["citation"] == {
        "report_id": "sample-annual-report-pdf-2025",
        "page_number": 1,
        "chunk_id": "sample-annual-report.pdf:page-1:chunk-0",
        "excerpt": "Operating revenue",
    }
    assert payload["risks"]
    assert payload["risks"][0]["citation"] == {
        "report_id": "sample-annual-report-pdf-2025",
        "page_number": 2,
        "chunk_id": "sample-annual-report.pdf:page-2:chunk-0",
        "excerpt": "Cash flow pressure increased during the reporting period.",
    }

    indexed = store.search("Operating", report_id=payload["report_id"], limit=10)
    assert indexed
    assert {result.report_id for result in indexed} == {payload["report_id"]}


def test_analyze_report_pdf_succeeds_when_risk_extraction_returns_no_grounded_risks():
    store = InMemoryVectorStore()
    app = create_app(vector_store=store, chat_model=EmptyRiskReportAnalysisChatModel())
    pdf_path = FIXTURES_DIR / "sample-annual-report.pdf"

    with pdf_path.open("rb") as file:
        response = TestClient(app).post(
            "/reports/pdf/analyze",
            files={"file": ("sample-annual-report.pdf", file, "application/pdf")},
        )

    assert response.status_code == 200
    payload = response.json()
    assert payload["chunks"]
    assert payload["metrics"]
    assert payload["risks"] == []
    indexed = store.search("Operating", report_id=payload["report_id"], limit=10)
    assert indexed


def test_analyze_report_pdf_returns_clear_error_for_broken_pdf():
    app = create_app(vector_store=InMemoryVectorStore(), chat_model=FakeReportAnalysisChatModel())
    pdf_path = FIXTURES_DIR / "broken-report.pdf"

    with pdf_path.open("rb") as file:
        response = TestClient(app).post(
            "/reports/pdf/analyze",
            files={"file": ("broken-report.pdf", file, "application/pdf")},
        )

    assert response.status_code == 400
    assert response.json() == {"detail": "Unable to read PDF: broken-report.pdf"}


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
        "status",
        "delta",
        "delta",
        "status",
        "metadata",
        "status",
    ]
    status_stages = [
        line.split('"stage":"', 1)[1].split('"', 1)[0]
        for line in response.text.splitlines()
        if line.startswith('data: {"stage":"')
    ]
    assert status_stages == ["reading", "research", "generating", "verification", "completed"]
    assert '"stage":"completed"' in response.text
    assert '"model":"deepseek-v4-flash"' in response.text
    assert response.headers["cache-control"] == "no-cache"
    assert response.headers["x-accel-buffering"] == "no"


def test_chat_stream_uses_session_id_to_restore_memory_context():
    memory = InMemorySessionMemory()
    model = RecordingStreamingChatModel()
    app = create_app(
        vector_store=InMemoryVectorStore(),
        chat_model=model,
        session_memory=memory,
    )
    client = TestClient(app)

    first = client.post("/chat/stream", json={"message": "第一问", "session_id": "session-1"})
    second = client.post("/chat/stream", json={"message": "继续", "session_id": "session-1"})

    assert first.status_code == 200
    assert second.status_code == 200
    assert "历史会话上下文" not in model.prompts[0]
    assert "历史会话上下文" in model.prompts[1]
    assert "用户：第一问" in model.prompts[1]
    assert "助手：回答1" in model.prompts[1]
    snapshot = memory.load("session-1")
    assert [message.content for message in snapshot.chat_history] == ["第一问", "回答1", "继续", "回答2"]
    assert "verification:" in snapshot.intermediate_reasoning_summary


def test_chat_stream_passes_report_id_scope_to_retrieval_and_metadata():
    store = InMemoryVectorStore()
    store.add_chunks(
        [DocumentChunk(text="2024 年报显示收入为 80 亿元。", source_path="acme-2024.pdf", chunk_id="acme-2024.pdf:page-8:chunk-0")],
        report_id="rpt-2024",
    )
    store.add_chunks(
        [DocumentChunk(text="2025 年报显示收入为 120 亿元。", source_path="acme-2025.pdf", chunk_id="acme-2025.pdf:page-12:chunk-0")],
        report_id="rpt-2025",
    )
    app = create_app(
        vector_store=store,
        chat_model=FakeChatModel(),
        chat_model_ready=True,
        embedding_model_ready=True,
        vector_store_ready=True,
    )

    response = TestClient(app).post(
        "/chat/stream",
        json={"message": "收入是多少？", "report_id": "rpt-2025"},
    )

    assert response.status_code == 200
    assert '"report_id":"rpt-2025"' in response.text
    assert '"page_number":12' in response.text
    assert "2025 年报显示收入为 120 亿元。" in response.text
    assert "2024 年报显示收入为 80 亿元。" not in response.text


def test_chat_stream_skips_memory_when_session_memory_is_disabled():
    memory = DisabledSessionMemory()
    model = RecordingStreamingChatModel()
    app = create_app(
        vector_store=InMemoryVectorStore(),
        chat_model=model,
        session_memory=memory,
    )
    client = TestClient(app)

    client.post("/chat/stream", json={"message": "第一问", "session_id": "session-1"})
    client.post("/chat/stream", json={"message": "继续", "session_id": "session-1"})

    assert "历史会话上下文" not in model.prompts[1]
    assert memory.load("session-1").chat_history == []


def test_chat_stream_without_model_returns_fixed_error_code(monkeypatch):
    settings = Settings(_env_file=None, deepseek_api_key="")
    monkeypatch.setattr("learning_agent.api.app.get_settings", lambda: settings)
    app = create_app(vector_store=InMemoryVectorStore())

    response = TestClient(app).post("/chat/stream", json={"message": "你好"})

    assert response.status_code == 200
    assert "event: error" in response.text
    assert '"code":"MODEL_NOT_CONFIGURED"' in response.text


def test_chat_without_api_key_does_not_initialize_vector_runtime(monkeypatch):
    settings = Settings(_env_file=None, deepseek_api_key="")
    calls = []
    monkeypatch.setattr("learning_agent.api.app.get_settings", lambda: settings)
    monkeypatch.setattr(
        "learning_agent.api.app.build_embeddings",
        lambda actual: calls.append(actual) or (_ for _ in ()).throw(RuntimeError("must not run")),
    )
    app = create_app()

    response = TestClient(app).post("/chat/stream", json={"message": "你好"})

    assert '"code":"MODEL_NOT_CONFIGURED"' in response.text
    assert calls == []


def test_chat_stream_hides_model_failure_details():
    app = create_app(
        vector_store=InMemoryVectorStore(),
        chat_model=FailingChatModel(),
    )

    response = TestClient(app).post("/chat/stream", json={"message": "你好"})

    assert "event: error" in response.text
    assert '"code":"INTERNAL_ERROR"' in response.text
    assert "secret authorization header" not in response.text


def test_chat_stream_maps_model_authentication_failure():
    app = create_app(
        vector_store=InMemoryVectorStore(),
        chat_model=AuthFailingChatModel(),
    )

    response = TestClient(app).post("/chat/stream", json={"message": "你好"})

    assert "event: error" in response.text
    assert '"code":"MODEL_AUTH_FAILED"' in response.text
    assert "provider rejected" not in response.text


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


def test_cors_allows_localhost_loopback_alias_for_dev_frontend():
    app = create_app(
        vector_store=InMemoryVectorStore(),
        chat_model=FakeChatModel(),
        frontend_origin="http://localhost:5173",
    )
    response = TestClient(app).options(
        "/health",
        headers={
            "Origin": "http://127.0.0.1:5173",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://127.0.0.1:5173"


def test_create_app_does_not_build_runtime(monkeypatch):
    settings = Settings(_env_file=None, deepseek_api_key="test-key")
    calls = []

    def fail_if_called(*args, **kwargs):
        calls.append((args, kwargs))
        raise AssertionError("runtime builder called during import or create_app")

    monkeypatch.setattr("learning_agent.api.app.get_settings", lambda: settings)
    monkeypatch.setattr("learning_agent.api.app.build_embeddings", fail_if_called)
    monkeypatch.setattr("learning_agent.api.app.build_chat_model", fail_if_called)

    app = create_app()
    response = TestClient(app).get("/health")

    assert response.status_code == 200
    assert response.json()["chat_model_ready"] is True
    assert response.json()["embedding_model_ready"] is False
    assert response.json()["vector_store_ready"] is False
    assert calls == []


def test_concurrent_vector_initialization_builds_once(monkeypatch):
    settings = Settings(_env_file=None, deepseek_api_key="")
    calls = []

    class SlowMilvusClient:
        def __init__(self, **kwargs):
            calls.append(kwargs)
            time.sleep(0.05)

    monkeypatch.setattr("learning_agent.api.app.get_settings", lambda: settings)
    monkeypatch.setattr("learning_agent.api.app.build_embeddings", lambda actual: object())
    monkeypatch.setattr("learning_agent.api.app.build_milvus_uri", lambda actual: "test.db")
    monkeypatch.setattr("pymilvus.MilvusClient", SlowMilvusClient)
    runtime = create_app().state.runtime

    with ThreadPoolExecutor(max_workers=4) as executor:
        stores = list(executor.map(lambda _: runtime.ensure_vector_store(), range(4)))

    assert len(calls) == 1
    assert all(store is stores[0] for store in stores)


def test_concurrent_chat_initialization_builds_once(monkeypatch):
    settings = Settings(_env_file=None, deepseek_api_key="test-key")
    model = FakeChatModel()
    calls = []

    def slow_build(actual):
        calls.append(actual)
        time.sleep(0.05)
        return model

    monkeypatch.setattr("learning_agent.api.app.get_settings", lambda: settings)
    monkeypatch.setattr("learning_agent.api.app.build_chat_model", slow_build)
    runtime = create_app(vector_store=InMemoryVectorStore()).state.runtime

    with ThreadPoolExecutor(max_workers=4) as executor:
        models = list(executor.map(lambda _: runtime.ensure_chat_model(), range(4)))

    assert calls == [settings]
    assert all(built_model is model for built_model in models)


def test_first_index_builds_vector_runtime_once_and_updates_health(monkeypatch, tmp_path):
    knowledge_base = tmp_path / "knowledge_base"
    knowledge_base.mkdir()
    (knowledge_base / "agent.md").write_text("# Agent\n\nAgent notes.", encoding="utf-8")
    settings = Settings(
        _env_file=None,
        deepseek_api_key="",
        knowledge_base_dir=knowledge_base,
    )
    class FakeEmbeddings:
        def embed_documents(self, texts):
            return [[0.1, 0.2, 0.3] for _ in texts]

    client_calls = []
    embedding_calls = []

    class FakeMilvusClient:
        def __init__(self, **kwargs):
            client_calls.append(("init", kwargs))
            self.collection_ready = False

        def has_collection(self, collection_name):
            client_calls.append(("has_collection", collection_name))
            return self.collection_ready

        def create_collection(self, **kwargs):
            client_calls.append(("create_collection", kwargs))
            self.collection_ready = True

        def insert(self, **kwargs):
            client_calls.append(("insert", kwargs))

        def delete(self, **kwargs):
            client_calls.append(("delete", kwargs))

    monkeypatch.setattr("learning_agent.api.app.get_settings", lambda: settings)
    monkeypatch.setattr(
        "learning_agent.api.app.build_embeddings",
        lambda actual: embedding_calls.append(actual) or FakeEmbeddings(),
    )
    monkeypatch.setattr("learning_agent.api.app.build_milvus_uri", lambda actual: "test.db")
    monkeypatch.setattr("pymilvus.MilvusClient", FakeMilvusClient)

    client = TestClient(create_app())

    assert client.get("/health").json()["embedding_model_ready"] is False
    assert client.post("/documents/index").status_code == 200
    assert client.post("/documents/index").status_code == 200
    health = client.get("/health").json()

    assert health["embedding_model_ready"] is True
    assert health["vector_store_ready"] is True
    assert embedding_calls == [settings]
    assert client_calls[:5] == [
        ("init", {"uri": "test.db"}),
        ("has_collection", "learning_notes_bge_v1"),
        (
            "create_collection",
            {
                "collection_name": "learning_notes_bge_v1",
                "dimension": 3,
                "metric_type": "COSINE",
                "auto_id": True,
            },
        ),
        (
            "delete",
            {
                "collection_name": "learning_notes_bge_v1",
                "filter": 'report_id == ""',
            },
        ),
        (
            "insert",
            {
                "collection_name": "learning_notes_bge_v1",
                "data": [
                    {
                        "chunk_key": client_calls[4][1]["data"][0]["chunk_key"],
                        "vector": [0.1, 0.2, 0.3],
                        "text": "# Agent\n\nAgent notes.",
                        "source_path": "agent.md",
                        "chunk_id": "agent.md:0",
                        "report_id": "",
                        "company": "",
                        "year": 0,
                    }
                ],
            },
        ),
    ]


def test_vector_runtime_failure_is_safe_and_not_retried(monkeypatch, caplog):
    settings = Settings(_env_file=None, deepseek_api_key="")
    calls = []
    monkeypatch.setattr("learning_agent.api.app.get_settings", lambda: settings)

    def fail_build(actual):
        calls.append(actual)
        raise RuntimeError("secret vector connection string")

    monkeypatch.setattr("learning_agent.api.app.build_embeddings", fail_build)

    app = create_app()
    client = TestClient(app)

    with caplog.at_level(logging.ERROR, logger="learning_agent.api.app"):
        first = client.post("/documents/index")
        second = client.post("/documents/index")

    health = client.get("/health").json()
    assert first.status_code == 503
    assert second.status_code == 503
    assert health["embedding_model_ready"] is False
    assert health["vector_store_ready"] is False
    assert calls == [settings]
    assert "secret vector connection string" not in first.text
    assert "secret vector connection string" not in caplog.text
    assert "RuntimeError" in caplog.text


def test_chat_lazily_builds_vector_store_in_thread_before_streaming(monkeypatch):
    settings = Settings(_env_file=None, deepseek_api_key="")
    store = InMemoryVectorStore()
    calls = []
    thread_calls = []

    monkeypatch.setattr("learning_agent.api.app.get_settings", lambda: settings)
    app = create_app(chat_model=FakeChatModel())
    runtime = app.state.runtime

    def ensure_vector_store():
        calls.append("vector")
        runtime.vector_store = store
        runtime.embedding_model_ready = True
        runtime.vector_store_ready = True
        return store

    async def recording_to_thread(function, *args):
        thread_calls.append(function)
        return function(*args)

    monkeypatch.setattr(runtime, "ensure_vector_store", ensure_vector_store)
    monkeypatch.setattr(asyncio, "to_thread", recording_to_thread)

    response = TestClient(app).post("/chat/stream", json={"message": "你好"})

    assert response.status_code == 200
    assert calls == ["vector"]
    assert thread_calls[0] is ensure_vector_store
    assert "event: delta" in response.text


def test_chat_returns_fixed_error_when_vector_runtime_is_not_ready(monkeypatch):
    settings = Settings(_env_file=None, deepseek_api_key="")
    monkeypatch.setattr("learning_agent.api.app.get_settings", lambda: settings)
    monkeypatch.setattr(
        "learning_agent.api.app.build_embeddings",
        lambda actual: (_ for _ in ()).throw(RuntimeError("secret vector failure")),
    )
    app = create_app(chat_model=FakeChatModel())

    response = TestClient(app).post("/chat/stream", json={"message": "你好"})

    assert "event: error" in response.text
    assert '"code":"VECTOR_STORE_NOT_READY"' in response.text
    assert "event: delta" not in response.text
    assert "secret vector failure" not in response.text


def test_chat_model_is_built_once_on_first_chat_and_health_is_dynamic(monkeypatch):
    settings = Settings(_env_file=None, deepseek_api_key="test-key")
    model = FakeChatModel()
    calls = []
    monkeypatch.setattr("learning_agent.api.app.get_settings", lambda: settings)
    monkeypatch.setattr(
        "learning_agent.api.app.build_chat_model",
        lambda actual: calls.append(actual) or model,
    )
    client = TestClient(create_app(vector_store=InMemoryVectorStore()))

    assert client.get("/health").json()["chat_model_ready"] is True
    assert client.post("/chat/stream", json={"message": "你好"}).status_code == 200
    assert client.post("/chat/stream", json={"message": "再问一次"}).status_code == 200

    assert calls == [settings]
    assert client.get("/health").json()["chat_model_ready"] is True


def test_model_request_failure_marks_chat_model_not_ready():
    app = create_app(
        vector_store=InMemoryVectorStore(),
        chat_model=FailingChatModel(),
    )
    client = TestClient(app)

    assert client.get("/health").json()["chat_model_ready"] is True
    response = client.post("/chat/stream", json={"message": "你好"})

    assert '"code":"INTERNAL_ERROR"' in response.text
    assert client.get("/health").json()["chat_model_ready"] is False


def test_retrieval_failure_does_not_mark_chat_model_not_ready():
    app = create_app(
        vector_store=FailingVectorStore(),
        chat_model=FakeChatModel(),
    )
    client = TestClient(app)

    assert client.get("/health").json()["chat_model_ready"] is True
    response = client.post(
        "/chat/stream",
        json={"message": "根据我的笔记解释 LangGraph"},
    )
    health = client.get("/health").json()

    assert "event: error" in response.text
    assert '"code":"INTERNAL_ERROR"' in response.text
    assert "secret vector search failure" not in response.text
    assert health["chat_model_ready"] is True


def test_lifespan_closes_injected_resources_once():
    store = ClosableVectorStore()
    model = ClosableChatModel()
    app = create_app(vector_store=store, chat_model=model)

    with TestClient(app) as client:
        assert client.get("/health").status_code == 200

    app.state.runtime.close()
    assert store.close_calls == 1
    assert model.close_calls == 1


def test_lifespan_awaits_async_chat_model_close():
    model = AsyncClosableChatModel()
    app = create_app(vector_store=InMemoryVectorStore(), chat_model=model)

    with TestClient(app) as client:
        assert client.get("/health").status_code == 200

    assert model.aclose_calls == 1


def test_lifespan_closes_production_milvus_store(monkeypatch, tmp_path):
    settings = Settings(
        _env_file=None,
        deepseek_api_key="",
        knowledge_base_dir=tmp_path,
    )
    milvus_instances = []

    class FakeMilvusClient:
        def __init__(self, **kwargs):
            self.close_calls = 0
            milvus_instances.append(self)

        def has_collection(self, collection_name):
            return True

        def insert(self, **kwargs):
            pass

        def delete(self, **kwargs):
            pass

        def close(self):
            self.close_calls += 1

    monkeypatch.setattr("learning_agent.api.app.get_settings", lambda: settings)
    monkeypatch.setattr(
        "learning_agent.api.app.build_embeddings",
        lambda actual: type(
            "FakeEmbeddings",
            (),
            {"embed_documents": lambda self, texts: [[0.1, 0.2, 0.3] for _ in texts]},
        )(),
    )
    monkeypatch.setattr("learning_agent.api.app.build_milvus_uri", lambda actual: "test.db")
    monkeypatch.setattr("pymilvus.MilvusClient", FakeMilvusClient)
    app = create_app()

    with TestClient(app) as client:
        assert client.post("/documents/index").status_code == 200

    assert len(milvus_instances) == 1
    assert milvus_instances[0].close_calls == 1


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
