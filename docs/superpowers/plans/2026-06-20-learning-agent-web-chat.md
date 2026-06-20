# Learning Agent Web Chat Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a responsive React chat workspace backed by the existing FastAPI/LangGraph Agent, using DeepSeek V4 Flash for generation, local BGE embeddings for RAG, true incremental SSE output, and inspectable source references.

**Architecture:** Keep the Python Agent as the system of record. Add provider-neutral configuration, a local embedding adapter, an async streaming service around the existing tool/retrieval logic, and a stable SSE API. Build a separate React + Vite TypeScript client whose API parser, chat reducer, UI components, and responsive source panel remain independently testable.

**Tech Stack:** Python 3.11+, FastAPI, LangGraph, LangChain OpenAI-compatible client, Hugging Face BGE embeddings, Milvus Lite, pytest, React, TypeScript, Vite, Vitest, Testing Library, React Markdown, Lucide React.

---

## File Structure

### Backend files

- Modify `pyproject.toml`: add local Hugging Face embedding dependencies.
- Modify `.env.example`: replace OpenAI-specific example values with safe DeepSeek/BGE placeholders.
- Modify `src/learning_agent/config.py`: define provider-neutral runtime settings and readiness properties.
- Modify `src/learning_agent/llm/factory.py`: construct the DeepSeek OpenAI-compatible chat client.
- Create `src/learning_agent/knowledge/embeddings.py`: construct local BGE embeddings behind a small factory.
- Modify `src/learning_agent/api/schemas.py`: add health, source excerpt, model metadata, and index model fields.
- Modify `src/learning_agent/knowledge/indexer.py`: report the embedding model used by indexing.
- Create `src/learning_agent/api/errors.py`: map internal exceptions to stable client-safe error payloads.
- Create `src/learning_agent/agent/streaming.py`: prepare Agent context and stream model chunks as typed events.
- Modify `src/learning_agent/api/app.py`: add CORS, richer health state, lazy runtime construction, and async SSE.
- Modify `src/learning_agent/api/sse.py`: keep SSE formatting small and deterministic.
- Modify `README.md`: document secure local configuration and two-process startup.

### Backend test files

- Modify `tests/test_config.py`.
- Modify `tests/test_llm_factory.py`.
- Create `tests/test_embeddings.py`.
- Modify `tests/test_api_schemas.py`.
- Modify `tests/test_indexer.py`.
- Create `tests/test_api_errors.py`.
- Create `tests/test_agent_streaming.py`.
- Modify `tests/test_api_app.py`.

### Frontend files

- Create `frontend/` with the Vite React TypeScript template.
- Modify `frontend/package.json`: add runtime and test dependencies/scripts.
- Create `frontend/src/api/types.ts`: shared API/SSE data types.
- Create `frontend/src/api/sse.ts`: streaming `fetch()` parser for POST SSE.
- Create `frontend/src/api/client.ts`: health and chat HTTP client.
- Create `frontend/src/chat/reducer.ts`: deterministic chat state transitions.
- Create `frontend/src/chat/useChat.ts`: request lifecycle, abort, and retry orchestration.
- Create `frontend/src/components/Header.tsx`.
- Create `frontend/src/components/Welcome.tsx`.
- Create `frontend/src/components/MessageList.tsx`.
- Create `frontend/src/components/Composer.tsx`.
- Create `frontend/src/components/SourcePanel.tsx`.
- Modify `frontend/src/App.tsx`: compose the workspace.
- Replace `frontend/src/index.css`: implement the quiet professional responsive design.
- Modify `frontend/vite.config.ts`: add Vitest/jsdom config.

### Frontend test files

- Create `frontend/src/test/setup.ts`.
- Create `frontend/src/api/sse.test.ts`.
- Create `frontend/src/chat/reducer.test.ts`.
- Create `frontend/src/components/SourcePanel.test.tsx`.
- Create `frontend/src/App.test.tsx`.

---

### Task 1: Secure Provider-Neutral Configuration

**Files:**
- Modify: `.env.example`
- Modify: `src/learning_agent/config.py`
- Test: `tests/test_config.py`

- [ ] **Step 1: Replace the configuration tests with DeepSeek/BGE expectations**

Add these tests while preserving the existing data-path assertion:

```python
from pathlib import Path

from learning_agent.config import Settings


def test_settings_have_deepseek_and_local_embedding_defaults(tmp_path: Path):
    settings = Settings(_env_file=None, data_dir=tmp_path / "data")

    assert settings.llm_provider == "deepseek"
    assert settings.deepseek_base_url == "https://api.deepseek.com"
    assert settings.chat_model == "deepseek-v4-flash"
    assert settings.embedding_provider == "local"
    assert settings.embedding_model == "BAAI/bge-small-zh-v1.5"
    assert settings.frontend_origin == "http://localhost:5173"
    assert settings.milvus_collection == "learning_notes_bge_v1"


def test_settings_detect_chat_api_key_readiness(tmp_path: Path):
    ready = Settings(_env_file=None, deepseek_api_key="test-key", data_dir=tmp_path / "data")
    missing = Settings(_env_file=None, deepseek_api_key="", data_dir=tmp_path / "data")

    assert ready.has_chat_api_key is True
    assert missing.has_chat_api_key is False
```

- [ ] **Step 2: Run the focused test and verify it fails**

Run:

```bash
.venv/bin/python -m pytest tests/test_config.py -q
```

Expected: FAIL because `llm_provider`, `deepseek_api_key`, `deepseek_base_url`, `embedding_provider`, `frontend_origin`, and `has_chat_api_key` do not exist.

- [ ] **Step 3: Implement provider-neutral settings**

Replace the OpenAI-specific fields in `Settings` with:

```python
class Settings(BaseSettings):
    app_name: str = "Personal Learning Knowledge Agent"
    llm_provider: str = Field(default="deepseek", validation_alias="LLM_PROVIDER")
    deepseek_api_key: str = Field(default="", validation_alias="DEEPSEEK_API_KEY")
    deepseek_base_url: str = Field(
        default="https://api.deepseek.com",
        validation_alias="DEEPSEEK_BASE_URL",
    )
    chat_model: str = Field(default="deepseek-v4-flash", validation_alias="CHAT_MODEL")
    embedding_provider: str = Field(default="local", validation_alias="EMBEDDING_PROVIDER")
    embedding_model: str = Field(
        default="BAAI/bge-small-zh-v1.5",
        validation_alias="EMBEDDING_MODEL",
    )
    frontend_origin: str = Field(
        default="http://localhost:5173",
        validation_alias="FRONTEND_ORIGIN",
    )
    knowledge_base_dir: Path = Field(
        default=Path("knowledge_base"),
        validation_alias="KNOWLEDGE_BASE_DIR",
    )
    data_dir: Path = Field(default=Path(".data"), validation_alias="DATA_DIR")
    milvus_collection: str = Field(
        default="learning_notes_bge_v1",
        validation_alias="MILVUS_COLLECTION",
    )

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    @property
    def has_chat_api_key(self) -> bool:
        return bool(self.deepseek_api_key.strip())

    @property
    def milvus_db_path(self) -> Path:
        return self.data_dir / "milvus_lite.db"
```

Replace `.env.example` completely with safe values:

```text
LLM_PROVIDER=deepseek
DEEPSEEK_API_KEY=
DEEPSEEK_BASE_URL=https://api.deepseek.com
CHAT_MODEL=deepseek-v4-flash
EMBEDDING_PROVIDER=local
EMBEDDING_MODEL=BAAI/bge-small-zh-v1.5
FRONTEND_ORIGIN=http://localhost:5173
KNOWLEDGE_BASE_DIR=knowledge_base
DATA_DIR=.data
MILVUS_COLLECTION=learning_notes_bge_v1
```

- [ ] **Step 4: Run the focused tests**

Run:

```bash
.venv/bin/python -m pytest tests/test_config.py -q
```

Expected: PASS.

- [ ] **Step 5: Scan for the revoked key and OpenAI-specific readiness names**

Run:

```bash
rg -n "sk-[A-Za-z0-9_-]{12,}|has_openai_api_key|OPENAI_API_KEY" . \
  --hidden -g '!.git/**' -g '!.venv/**' -g '!frontend/node_modules/**'
```

Expected: no output.

- [ ] **Step 6: Commit**

```bash
git add .env.example src/learning_agent/config.py tests/test_config.py
git commit -m "refactor: add provider-neutral model settings"
```

---

### Task 2: DeepSeek Chat Model Factory and Safe Error Mapping

**Files:**
- Modify: `src/learning_agent/llm/factory.py`
- Create: `src/learning_agent/api/errors.py`
- Modify: `tests/test_llm_factory.py`
- Create: `tests/test_api_errors.py`

- [ ] **Step 1: Add failing factory tests**

Add:

```python
from pathlib import Path

from learning_agent.config import Settings
from learning_agent.llm.factory import build_chat_model, build_milvus_uri


def test_build_chat_model_uses_deepseek_openai_compatible_settings(tmp_path: Path):
    settings = Settings(
        _env_file=None,
        deepseek_api_key="test-key",
        deepseek_base_url="https://api.deepseek.com",
        chat_model="deepseek-v4-flash",
        data_dir=tmp_path / "data",
    )

    model = build_chat_model(settings)

    assert model.model_name == "deepseek-v4-flash"
    assert str(model.openai_api_base).rstrip("/") == "https://api.deepseek.com"
    assert model.streaming is True
```

- [ ] **Step 2: Add failing error-mapping tests**

Create `tests/test_api_errors.py`:

```python
from learning_agent.api.errors import ClientError, map_exception


def test_map_exception_hides_internal_message():
    error = map_exception(RuntimeError("secret authorization header"))

    assert error == ClientError(
        code="INTERNAL_ERROR",
        message="服务暂时不可用，请稍后重试。",
    )
    assert "secret" not in error.message


def test_map_exception_identifies_authentication_failure():
    error = map_exception(Exception("Error code: 401 invalid api key"))

    assert error.code == "MODEL_AUTH_FAILED"
    assert "API Key" in error.message
```

- [ ] **Step 3: Run tests and verify they fail**

Run:

```bash
.venv/bin/python -m pytest tests/test_llm_factory.py tests/test_api_errors.py -q
```

Expected: FAIL because the factory still uses `openai_api_key` and `errors.py` does not exist.

- [ ] **Step 4: Implement the DeepSeek factory**

Use:

```python
from langchain_openai import ChatOpenAI

from learning_agent.config import Settings


def build_chat_model(settings: Settings) -> ChatOpenAI:
    return ChatOpenAI(
        model=settings.chat_model,
        api_key=settings.deepseek_api_key,
        base_url=settings.deepseek_base_url,
        streaming=True,
    )


def build_milvus_uri(settings: Settings) -> str:
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    return str(settings.milvus_db_path)
```

Remove `OpenAIEmbeddings` and `build_embeddings()` from this module.

- [ ] **Step 5: Implement stable client errors**

Create:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class ClientError:
    code: str
    message: str


def map_exception(exc: Exception) -> ClientError:
    text = str(exc).lower()
    if "401" in text or "api key" in text or "authentication" in text:
        return ClientError(
            code="MODEL_AUTH_FAILED",
            message="模型认证失败，请检查 DeepSeek API Key。",
        )
    if "429" in text or "rate limit" in text:
        return ClientError(
            code="MODEL_RATE_LIMITED",
            message="模型请求过于频繁，请稍后重试。",
        )
    if "timeout" in text or "timed out" in text:
        return ClientError(
            code="MODEL_TIMEOUT",
            message="模型响应超时，请重试。",
        )
    return ClientError(
        code="INTERNAL_ERROR",
        message="服务暂时不可用，请稍后重试。",
    )
```

- [ ] **Step 6: Run focused tests**

Run:

```bash
.venv/bin/python -m pytest tests/test_llm_factory.py tests/test_api_errors.py -q
```

Expected: PASS.

- [ ] **Step 7: Commit**

```bash
git add src/learning_agent/llm/factory.py src/learning_agent/api/errors.py \
  tests/test_llm_factory.py tests/test_api_errors.py
git commit -m "feat: configure DeepSeek chat model"
```

---

### Task 3: Local BGE Embedding Factory

**Files:**
- Modify: `pyproject.toml`
- Create: `src/learning_agent/knowledge/embeddings.py`
- Create: `tests/test_embeddings.py`

- [ ] **Step 1: Add a failing dependency-free factory test**

Create:

```python
from pathlib import Path

from learning_agent.config import Settings
from learning_agent.knowledge.embeddings import build_embeddings


class Encoded:
    def __init__(self, values):
        self.values = values

    def tolist(self):
        return self.values


class FakeSentenceTransformer:
    def __init__(self, model_name: str, device: str):
        self.model_name = model_name
        self.device = device
        self.calls = []

    def encode(self, texts, normalize_embeddings: bool):
        self.calls.append((texts, normalize_embeddings))
        if isinstance(texts, str):
            return Encoded([0.1, 0.2])
        return Encoded([[0.1, 0.2] for _ in texts])


def test_build_embeddings_configures_local_bge_and_query_instruction(tmp_path: Path):
    settings = Settings(
        _env_file=None,
        embedding_model="BAAI/bge-small-zh-v1.5",
        data_dir=tmp_path / "data",
    )

    embeddings = build_embeddings(settings, model_class=FakeSentenceTransformer)
    query = embeddings.embed_query("LangGraph")

    assert embeddings._model.model_name == "BAAI/bge-small-zh-v1.5"
    assert embeddings._model.device == "cpu"
    assert embeddings._model.calls[0][0].startswith("为这个句子生成表示")
    assert query == [0.1, 0.2]
```

- [ ] **Step 2: Run the test and verify it fails**

Run:

```bash
.venv/bin/python -m pytest tests/test_embeddings.py -q
```

Expected: FAIL because `knowledge/embeddings.py` does not exist.

- [ ] **Step 3: Add local embedding dependencies**

Add to `pyproject.toml` dependencies:

```toml
"sentence-transformers>=3.0.0",
```

Then install:

```bash
.venv/bin/pip install -e ".[dev]"
```

Expected: installation succeeds. The model itself must not download during installation.

- [ ] **Step 4: Implement the injectable BGE factory**

Create:

```python
from typing import Any

from learning_agent.config import Settings


QUERY_INSTRUCTION = "为这个句子生成表示以用于检索相关文章："


class LocalBgeEmbeddings:
    def __init__(self, model: Any, query_instruction: str = QUERY_INSTRUCTION):
        self._model = model
        self._query_instruction = query_instruction

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        vectors = self._model.encode(texts, normalize_embeddings=True)
        return vectors.tolist()

    def embed_query(self, text: str) -> list[float]:
        vector = self._model.encode(
            self._query_instruction + text,
            normalize_embeddings=True,
        )
        return vector.tolist()


def build_embeddings(settings: Settings, model_class: Any | None = None):
    if settings.embedding_provider != "local":
        raise ValueError(f"unsupported embedding provider: {settings.embedding_provider}")

    if model_class is None:
        from sentence_transformers import SentenceTransformer

        model_class = SentenceTransformer

    model = model_class(
        settings.embedding_model,
        device="cpu",
    )
    return LocalBgeEmbeddings(model)
```

- [ ] **Step 5: Run the focused test**

Run:

```bash
.venv/bin/python -m pytest tests/test_embeddings.py -q
```

Expected: PASS without downloading a model.

- [ ] **Step 6: Run all backend tests**

Run:

```bash
.venv/bin/python -m pytest -q
```

Expected: all tests pass.

- [ ] **Step 7: Commit**

```bash
git add pyproject.toml src/learning_agent/knowledge/embeddings.py tests/test_embeddings.py
git commit -m "feat: add local BGE embeddings"
```

---

### Task 4: Rich Health, Index, and Source Schemas

**Files:**
- Modify: `src/learning_agent/api/schemas.py`
- Modify: `src/learning_agent/knowledge/indexer.py`
- Modify: `tests/test_api_schemas.py`
- Modify: `tests/test_indexer.py`

- [ ] **Step 1: Add failing schema tests**

Add:

```python
from learning_agent.api.schemas import (
    HealthResponse,
    IndexResult,
    SourceReference,
)


def test_health_response_reports_component_readiness():
    health = HealthResponse(
        status="ok",
        chat_model_ready=True,
        embedding_model_ready=True,
        vector_store_ready=True,
        chat_model="deepseek-v4-flash",
    )

    assert health.chat_model == "deepseek-v4-flash"
    assert health.vector_store_ready is True


def test_source_reference_keeps_excerpt():
    source = SourceReference(
        path="knowledge_base/python.md",
        title="python",
        chunk_id="python.md:0",
        excerpt="Python 学习笔记",
    )

    assert source.excerpt == "Python 学习笔记"


def test_index_result_reports_embedding_model():
    result = IndexResult(
        files_indexed=2,
        chunks_indexed=7,
        embedding_model="BAAI/bge-small-zh-v1.5",
        message="Indexed 2 files",
    )

    assert result.embedding_model == "BAAI/bge-small-zh-v1.5"
```

- [ ] **Step 2: Run tests and verify failure**

Run:

```bash
.venv/bin/python -m pytest tests/test_api_schemas.py tests/test_indexer.py -q
```

Expected: FAIL because the new fields and health schema do not exist.

- [ ] **Step 3: Implement the schemas**

Add:

```python
class HealthResponse(BaseModel):
    status: str
    chat_model_ready: bool
    embedding_model_ready: bool
    vector_store_ready: bool
    chat_model: str


class SourceReference(BaseModel):
    path: str
    title: str | None = None
    chunk_id: str
    excerpt: str


class IndexResult(BaseModel):
    files_indexed: int
    chunks_indexed: int
    embedding_model: str
    message: str


class AgentResponseMetadata(BaseModel):
    sources: list[SourceReference] = Field(default_factory=list)
    tools_used: list[str] = Field(default_factory=list)
    model: str
```

- [ ] **Step 4: Pass the embedding model through the indexer**

Change the signature:

```python
def index_markdown_directory(
    root: Path,
    vector_store: VectorStore,
    embedding_model: str,
) -> IndexResult:
```

Return:

```python
return IndexResult(
    files_indexed=len(files),
    chunks_indexed=len(chunks),
    embedding_model=embedding_model,
    message=f"Indexed {len(files)} files into {len(chunks)} chunks",
)
```

Update `tests/test_indexer.py` calls to pass `"BAAI/bge-small-zh-v1.5"` and assert the field.

- [ ] **Step 5: Run focused tests**

Run:

```bash
.venv/bin/python -m pytest tests/test_api_schemas.py tests/test_indexer.py -q
```

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add src/learning_agent/api/schemas.py src/learning_agent/knowledge/indexer.py \
  tests/test_api_schemas.py tests/test_indexer.py
git commit -m "feat: enrich API response metadata"
```

---

### Task 5: Agent Context Preparation and True Model Streaming

**Files:**
- Modify: `src/learning_agent/agent/graph.py`
- Create: `src/learning_agent/agent/streaming.py`
- Test: `tests/test_agent_streaming.py`

- [ ] **Step 1: Add failing streaming tests**

Create:

```python
import asyncio

from learning_agent.agent.streaming import stream_learning_agent
from learning_agent.knowledge.documents import DocumentChunk
from learning_agent.knowledge.retriever import InMemoryVectorStore


class Chunk:
    def __init__(self, content: str):
        self.content = content


class FakeStreamingChatModel:
    async def astream(self, prompt: str):
        assert "LangGraph 使用状态图编排 Agent" in prompt
        for text in ["这是", "流式", "回答"]:
            yield Chunk(text)


def collect_events(generator):
    async def collect():
        return [event async for event in generator]

    return asyncio.run(collect())


def test_stream_learning_agent_emits_status_deltas_and_metadata():
    store = InMemoryVectorStore()
    store.add_chunks([
        DocumentChunk(
            text="LangGraph 使用状态图编排 Agent。",
            source_path="knowledge_base/agent.md",
            chunk_id="agent.md:0",
        )
    ])

    events = collect_events(
        stream_learning_agent(
            "根据我的笔记解释 LangGraph",
            store,
            FakeStreamingChatModel(),
            model_name="deepseek-v4-flash",
        )
    )

    assert [event["event"] for event in events] == [
        "status",
        "status",
        "delta",
        "delta",
        "delta",
        "metadata",
        "status",
    ]
    assert events[0]["data"]["stage"] == "retrieving"
    assert events[2]["data"] == {"text": "这是"}
    assert events[-2]["data"]["sources"][0]["excerpt"] == "LangGraph 使用状态图编排 Agent。"
    assert events[-2]["data"]["model"] == "deepseek-v4-flash"
    assert events[-1]["data"]["stage"] == "completed"
```

- [ ] **Step 2: Run the test and verify failure**

Run:

```bash
.venv/bin/python -m pytest tests/test_agent_streaming.py -q
```

Expected: FAIL because `agent/streaming.py` does not exist.

- [ ] **Step 3: Implement the event and source helpers**

Create:

```python
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any, TypedDict

from learning_agent.agent.graph import route_tools, run_tools
from learning_agent.agent.prompts import build_answer_prompt
from learning_agent.agent.state import AgentState
from learning_agent.knowledge.retriever import VectorStore


class StreamEvent(TypedDict):
    event: str
    data: dict[str, Any]


def _event(name: str, data: dict[str, Any]) -> StreamEvent:
    return {"event": name, "data": data}


def _source_payload(state: AgentState) -> list[dict[str, str | None]]:
    return [
        {
            "path": chunk.source_path,
            "title": Path(chunk.source_path).stem,
            "chunk_id": chunk.chunk_id,
            "excerpt": chunk.text,
        }
        for chunk in state.get("retrieved_chunks", [])
    ]
```

- [ ] **Step 4: Implement async model streaming**

Append:

```python
async def stream_learning_agent(
    message: str,
    vector_store: VectorStore,
    chat_model: Any,
    model_name: str,
) -> AsyncIterator[StreamEvent]:
    yield _event("status", {"stage": "retrieving", "message": "正在检索知识库"})

    state: AgentState = route_tools({"message": message})
    selected = state.get("selected_tools", [])
    if any(tool != "search_learning_notes" for tool in selected):
        yield _event("status", {"stage": "running_tools", "message": "正在运行学习工具"})
    state = run_tools(state, vector_store)

    context = "\n\n".join(
        f"来源：{chunk.source_path}\n{chunk.text}"
        for chunk in state.get("retrieved_chunks", [])
    )
    tool_results = "\n\n".join(state.get("tool_answer_parts", []))
    prompt = build_answer_prompt(message, context, tool_results)

    yield _event("status", {"stage": "generating", "message": "正在生成回答"})
    async for chunk in chat_model.astream(prompt):
        text = chunk.content if hasattr(chunk, "content") else str(chunk)
        if text:
            yield _event("delta", {"text": text})

    yield _event(
        "metadata",
        {
            "sources": _source_payload(state),
            "tools_used": state.get("tools_used", []),
            "model": model_name,
        },
    )
    yield _event("status", {"stage": "completed", "message": "回答完成"})
```

- [ ] **Step 5: Run focused and regression tests**

Before running tests, rename `_run_tools()` to the public `run_tools()` in
`src/learning_agent/agent/graph.py` and update `build_graph()`:

```python
def run_tools(state: AgentState, vector_store: VectorStore) -> AgentState:
    selected = state.get("selected_tools", [])
    retrieved_chunks = []
    tools_used = []
    answer_parts = []

    if "search_learning_notes" in selected:
        retrieved_chunks = search_learning_notes(state["message"], vector_store)
        tools_used.append("search_learning_notes")
    if "create_study_plan" in selected:
        plan = create_study_plan(state["message"], days=7)
        answer_parts.append(plan.model_dump_json())
        tools_used.append("create_study_plan")
    if "calculate" in selected:
        answer_parts.append(calculate(state["message"].replace("计算", "").strip()))
        tools_used.append("calculate")

    return {
        **state,
        "retrieved_chunks": retrieved_chunks,
        "tools_used": tools_used,
        "tool_answer_parts": answer_parts,
    }


graph.add_node("run_tools", lambda state: run_tools(state, vector_store))
```

This keeps the shared retrieval/tool preparation logic in one place instead of
duplicating it in the streaming service.

Run:

```bash
.venv/bin/python -m pytest tests/test_agent_streaming.py tests/test_agent_graph.py -q
```

Expected: PASS. Existing synchronous Agent behavior remains intact.

- [ ] **Step 6: Commit**

```bash
git add src/learning_agent/agent/graph.py src/learning_agent/agent/streaming.py \
  tests/test_agent_streaming.py
git commit -m "feat: stream agent responses incrementally"
```

---

### Task 6: FastAPI Runtime, CORS, Health, and SSE Integration

**Files:**
- Modify: `src/learning_agent/api/app.py`
- Modify: `tests/test_api_app.py`

- [ ] **Step 1: Add failing API tests for health, CORS, and SSE order**

Use a streaming fake:

```python
class Chunk:
    def __init__(self, content: str):
        self.content = content


class FakeChatModel:
    async def astream(self, prompt: str):
        for text in ["测试", "回答"]:
            yield Chunk(text)
```

Add:

```python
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

    assert response.json() == {
        "status": "ok",
        "chat_model_ready": True,
        "embedding_model_ready": True,
        "vector_store_ready": True,
        "chat_model": "deepseek-v4-flash",
    }


def test_chat_stream_emits_ordered_sse_events():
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
    assert response.text.index("event: status") < response.text.index("event: delta")
    assert "event: metadata" in response.text
    assert '"model":"deepseek-v4-flash"' in response.text


def test_cors_allows_configured_frontend_origin():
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
        },
    )

    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
```

- [ ] **Step 2: Run focused API tests and verify failure**

Run:

```bash
.venv/bin/python -m pytest tests/test_api_app.py -q
```

Expected: FAIL because `create_app()` does not expose component readiness, CORS, or async streaming.

- [ ] **Step 3: Refactor runtime construction**

In `create_app()`, accept deterministic test overrides:

```python
def create_app(
    vector_store: VectorStore | None = None,
    chat_model: Any | None = None,
    chat_model_ready: bool | None = None,
    embedding_model_ready: bool | None = None,
    vector_store_ready: bool | None = None,
    chat_model_name: str | None = None,
    frontend_origin: str | None = None,
) -> FastAPI:
```

Resolve runtime components without crashing the app when a model cannot load:

```python
settings = get_settings()
app = FastAPI(title=settings.app_name)
model = chat_model
store = vector_store

resolved_chat_ready = chat_model_ready if chat_model_ready is not None else model is not None
resolved_embedding_ready = (
    embedding_model_ready if embedding_model_ready is not None else vector_store is not None
)
resolved_vector_ready = (
    vector_store_ready if vector_store_ready is not None else vector_store is not None
)

if model is None and settings.has_chat_api_key:
    try:
        model = build_chat_model(settings)
        resolved_chat_ready = True
    except Exception:
        resolved_chat_ready = False

if store is None:
    try:
        from langchain_community.vectorstores.milvus import Milvus

        embeddings = build_embeddings(settings)
        raw_store = Milvus(
            embedding_function=embeddings,
            collection_name=settings.milvus_collection,
            connection_args={"uri": build_milvus_uri(settings)},
            auto_id=True,
        )
        store = MilvusVectorStore(raw_store)
        resolved_embedding_ready = True
        resolved_vector_ready = True
    except Exception:
        store = InMemoryVectorStore()
        resolved_embedding_ready = False
        resolved_vector_ready = False
```

The new collection name `learning_notes_bge_v1` prevents the previous
OpenAI-sized vectors from sharing an incompatible Milvus schema with the
512-dimensional BGE vectors.

- [ ] **Step 4: Add CORS and health response**

Add:

```python
from fastapi.middleware.cors import CORSMiddleware

origin = frontend_origin or settings.frontend_origin
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin],
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type"],
)
```

Return:

```python
@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(
        status="ok",
        chat_model_ready=resolved_chat_ready,
        embedding_model_ready=resolved_embedding_ready,
        vector_store_ready=resolved_vector_ready,
        chat_model=chat_model_name or settings.chat_model,
    )
```

- [ ] **Step 5: Replace the chat endpoint with an async SSE generator**

Use:

```python
@app.post("/chat/stream")
def chat_stream(request: ChatRequest) -> StreamingResponse:
    async def events():
        if model is None:
            error = ClientError(
                code="MODEL_NOT_CONFIGURED",
                message="聊天模型尚未配置，请检查 DeepSeek API Key。",
            )
            yield format_sse("error", error.__dict__)
            return

        try:
            async for item in stream_learning_agent(
                request.message,
                store,
                model,
                model_name=chat_model_name or settings.chat_model,
            ):
                yield format_sse(item["event"], item["data"])
        except Exception as exc:
            error = map_exception(exc)
            yield format_sse("error", error.__dict__)

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
```

Update `/documents/index` to pass `settings.embedding_model`.

Return a clear 503 when the production vector runtime is unavailable:

```python
from fastapi import HTTPException


@app.post("/documents/index", response_model=IndexResult)
def index_documents() -> IndexResult:
    if not resolved_embedding_ready or not resolved_vector_ready:
        raise HTTPException(
            status_code=503,
            detail="本地 Embedding 或向量库尚未就绪。",
        )
    return index_markdown_directory(
        settings.knowledge_base_dir,
        store,
        settings.embedding_model,
    )
```

- [ ] **Step 6: Run API and full backend tests**

Run:

```bash
.venv/bin/python -m pytest tests/test_api_app.py -q
.venv/bin/python -m pytest -q
```

Expected: all backend tests pass.

- [ ] **Step 7: Commit**

```bash
git add src/learning_agent/api/app.py tests/test_api_app.py
git commit -m "feat: expose streaming DeepSeek API"
```

---

### Task 7: Scaffold the React TypeScript Client

**Files:**
- Create: `frontend/`
- Modify: `.gitignore`
- Modify: `frontend/package.json`
- Modify: `frontend/vite.config.ts`
- Create: `frontend/src/test/setup.ts`

- [ ] **Step 1: Create the Vite project**

Run:

```bash
npm create vite@latest frontend -- --template react-ts
cd frontend
npm install
npm install react-markdown remark-gfm lucide-react
npm install -D vitest jsdom @testing-library/react @testing-library/jest-dom @testing-library/user-event
```

Expected: `frontend/package-lock.json` is created and installation succeeds.

- [ ] **Step 2: Add test scripts**

Ensure `frontend/package.json` scripts contain:

```json
{
  "dev": "vite",
  "build": "tsc -b && vite build",
  "lint": "eslint .",
  "test": "vitest run --passWithNoTests",
  "test:watch": "vitest"
}
```

- [ ] **Step 3: Configure Vitest**

Extend `frontend/vite.config.ts`:

```typescript
/// <reference types="vitest/config" />
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  test: {
    environment: "jsdom",
    setupFiles: "./src/test/setup.ts",
  },
});
```

Create `frontend/src/test/setup.ts`:

```typescript
import "@testing-library/jest-dom/vitest";
```

- [ ] **Step 4: Ignore generated frontend files**

Add:

```text
frontend/node_modules/
frontend/dist/
frontend/coverage/
```

to `.gitignore`.

- [ ] **Step 5: Verify the clean scaffold**

Run:

```bash
cd frontend
npm run lint
npm run build
npm test
```

Expected: lint and build pass; Vitest exits successfully even before feature tests are added.

- [ ] **Step 6: Commit**

```bash
git add .gitignore frontend
git commit -m "chore: scaffold React chat client"
```

---

### Task 8: Typed API Client and POST SSE Parser

**Files:**
- Create: `frontend/src/api/types.ts`
- Create: `frontend/src/api/sse.ts`
- Create: `frontend/src/api/client.ts`
- Create: `frontend/src/api/sse.test.ts`

- [ ] **Step 1: Write failing SSE parser tests**

Create:

```typescript
import { describe, expect, it } from "vitest";
import { parseSseStream } from "./sse";

function streamOf(...parts: string[]) {
  const encoder = new TextEncoder();
  return new ReadableStream<Uint8Array>({
    start(controller) {
      parts.forEach((part) => controller.enqueue(encoder.encode(part)));
      controller.close();
    },
  });
}

describe("parseSseStream", () => {
  it("parses events split across network chunks", async () => {
    const events = [];
    for await (const event of parseSseStream(streamOf(
      "event: del",
      "ta\ndata: {\"text\":\"你",
      "好\"}\n\n",
    ))) {
      events.push(event);
    }

    expect(events).toEqual([{ event: "delta", data: { text: "你好" } }]);
  });
});
```

- [ ] **Step 2: Run the test and verify failure**

Run:

```bash
cd frontend
npm test -- src/api/sse.test.ts
```

Expected: FAIL because the parser does not exist.

- [ ] **Step 3: Define shared API types**

Create `types.ts` with:

```typescript
export type HealthResponse = {
  status: string;
  chat_model_ready: boolean;
  embedding_model_ready: boolean;
  vector_store_ready: boolean;
  chat_model: string;
};

export type SourceReference = {
  path: string;
  title: string | null;
  chunk_id: string;
  excerpt: string;
};

export type StatusData = {
  stage: "retrieving" | "running_tools" | "generating" | "completed";
  message: string;
};

export type MetadataData = {
  sources: SourceReference[];
  tools_used: string[];
  model: string;
};

export type ErrorData = {
  code: string;
  message: string;
};

export type SseEvent =
  | { event: "status"; data: StatusData }
  | { event: "delta"; data: { text: string } }
  | { event: "metadata"; data: MetadataData }
  | { event: "error"; data: ErrorData };
```

- [ ] **Step 4: Implement the streaming parser**

Create:

```typescript
import type { SseEvent } from "./types";

export async function* parseSseStream(
  stream: ReadableStream<Uint8Array>,
): AsyncGenerator<SseEvent> {
  const reader = stream.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { value, done } = await reader.read();
    buffer += decoder.decode(value, { stream: !done });
    const frames = buffer.split("\n\n");
    buffer = frames.pop() ?? "";

    for (const frame of frames) {
      const eventLine = frame.split("\n").find((line) => line.startsWith("event: "));
      const dataLine = frame.split("\n").find((line) => line.startsWith("data: "));
      if (!eventLine || !dataLine) continue;

      yield {
        event: eventLine.slice(7),
        data: JSON.parse(dataLine.slice(6)),
      } as SseEvent;
    }

    if (done) break;
  }
}
```

- [ ] **Step 5: Implement the HTTP client**

Create:

```typescript
import { parseSseStream } from "./sse";
import type { HealthResponse, SseEvent } from "./types";

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000";

export async function getHealth(signal?: AbortSignal): Promise<HealthResponse> {
  const response = await fetch(`${API_BASE_URL}/health`, { signal });
  if (!response.ok) throw new Error("后端健康检查失败");
  return response.json();
}

export async function* streamChat(
  message: string,
  signal: AbortSignal,
): AsyncGenerator<SseEvent> {
  const response = await fetch(`${API_BASE_URL}/chat/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message }),
    signal,
  });
  if (!response.ok || !response.body) {
    throw new Error(`聊天请求失败：${response.status}`);
  }
  yield* parseSseStream(response.body);
}
```

- [ ] **Step 6: Run tests and type-check**

Run:

```bash
cd frontend
npm test -- src/api/sse.test.ts
npm run build
```

Expected: PASS.

- [ ] **Step 7: Commit**

```bash
git add frontend/src/api
git commit -m "feat: add typed streaming API client"
```

---

### Task 9: Chat Reducer, Abort, and Retry Lifecycle

**Files:**
- Create: `frontend/src/chat/reducer.ts`
- Create: `frontend/src/chat/useChat.ts`
- Create: `frontend/src/chat/reducer.test.ts`

- [ ] **Step 1: Write failing reducer tests**

Create:

```typescript
import { describe, expect, it } from "vitest";
import { initialChatState, chatReducer } from "./reducer";

describe("chatReducer", () => {
  it("appends streamed deltas and metadata to the active answer", () => {
    let state = chatReducer(initialChatState, {
      type: "requestStarted",
      message: "解释 LangGraph",
    });
    state = chatReducer(state, { type: "deltaReceived", text: "状态图" });
    state = chatReducer(state, { type: "deltaReceived", text: "工作流" });
    state = chatReducer(state, {
      type: "metadataReceived",
      metadata: {
        sources: [],
        tools_used: ["search_learning_notes"],
        model: "deepseek-v4-flash",
      },
    });

    expect(state.messages.at(-1)?.content).toBe("状态图工作流");
    expect(state.messages.at(-1)?.metadata?.model).toBe("deepseek-v4-flash");
  });

  it("keeps the original question when a request fails", () => {
    let state = chatReducer(initialChatState, {
      type: "requestStarted",
      message: "解释 RAG",
    });
    state = chatReducer(state, {
      type: "requestFailed",
      error: { code: "MODEL_TIMEOUT", message: "模型响应超时，请重试。" },
    });

    expect(state.lastQuestion).toBe("解释 RAG");
    expect(state.messages.at(-1)?.status).toBe("error");
  });
});
```

- [ ] **Step 2: Run tests and verify failure**

Run:

```bash
cd frontend
npm test -- src/chat/reducer.test.ts
```

Expected: FAIL because the reducer does not exist.

- [ ] **Step 3: Implement deterministic chat state**

Define:

```typescript
import type { ErrorData, MetadataData, SourceReference, StatusData } from "../api/types";

export type ChatMessage = {
  id: string;
  role: "user" | "assistant";
  content: string;
  status: "complete" | "streaming" | "error" | "stopped";
  metadata?: MetadataData;
  error?: ErrorData;
};

export type ChatState = {
  messages: ChatMessage[];
  isStreaming: boolean;
  status: StatusData | null;
  sources: SourceReference[];
  selectedSource: number | null;
  lastQuestion: string;
};

export const initialChatState: ChatState = {
  messages: [],
  isStreaming: false,
  status: null,
  sources: [],
  selectedSource: null,
  lastQuestion: "",
};

type ChatAction =
  | { type: "requestStarted"; message: string }
  | { type: "statusReceived"; status: StatusData }
  | { type: "deltaReceived"; text: string }
  | { type: "metadataReceived"; metadata: MetadataData }
  | { type: "requestCompleted" }
  | { type: "requestFailed"; error: ErrorData }
  | { type: "requestStopped" }
  | { type: "sourceSelected"; index: number | null };

function updateAssistant(
  messages: ChatMessage[],
  update: (message: ChatMessage) => ChatMessage,
): ChatMessage[] {
  const index = messages.findLastIndex((message) => message.role === "assistant");
  if (index < 0) return messages;
  return messages.map((message, messageIndex) =>
    messageIndex === index ? update(message) : message,
  );
}

export function chatReducer(state: ChatState, action: ChatAction): ChatState {
  if (action.type === "requestStarted") {
    return {
      ...state,
      messages: [
        ...state.messages,
        {
          id: crypto.randomUUID(),
          role: "user",
          content: action.message,
          status: "complete",
        },
        {
          id: crypto.randomUUID(),
          role: "assistant",
          content: "",
          status: "streaming",
        },
      ],
      isStreaming: true,
      status: null,
      sources: [],
      selectedSource: null,
      lastQuestion: action.message,
    };
  }

  if (action.type === "statusReceived") {
    return { ...state, status: action.status };
  }

  if (action.type === "deltaReceived") {
    return {
      ...state,
      messages: updateAssistant(state.messages, (message) => ({
        ...message,
        content: message.content + action.text,
      })),
    };
  }

  if (action.type === "metadataReceived") {
    return {
      ...state,
      sources: action.metadata.sources,
      messages: updateAssistant(state.messages, (message) => ({
        ...message,
        metadata: action.metadata,
      })),
    };
  }

  if (action.type === "requestCompleted") {
    return {
      ...state,
      isStreaming: false,
      status: null,
      messages: updateAssistant(state.messages, (message) => ({
        ...message,
        status: "complete",
      })),
    };
  }

  if (action.type === "requestFailed") {
    return {
      ...state,
      isStreaming: false,
      status: null,
      messages: updateAssistant(state.messages, (message) => ({
        ...message,
        status: "error",
        error: action.error,
      })),
    };
  }

  if (action.type === "requestStopped") {
    return {
      ...state,
      isStreaming: false,
      status: null,
      messages: updateAssistant(state.messages, (message) => ({
        ...message,
        status: "stopped",
      })),
    };
  }

  return {
    ...state,
    selectedSource: action.index,
  };
}
```

Use `crypto.randomUUID()` only when creating new messages.

- [ ] **Step 4: Implement `useChat`**

Implement the complete hook:

```typescript
import { useCallback, useReducer, useRef } from "react";
import { streamChat } from "../api/client";
import { chatReducer, initialChatState } from "./reducer";

export function useChat() {
  const [state, dispatch] = useReducer(chatReducer, initialChatState);
const controllerRef = useRef<AbortController | null>(null);

const send = useCallback(async (message: string) => {
  const normalized = message.trim();
  if (!normalized || state.isStreaming) return;

  const controller = new AbortController();
  controllerRef.current = controller;
  dispatch({ type: "requestStarted", message: normalized });

  try {
    for await (const event of streamChat(normalized, controller.signal)) {
      if (event.event === "status") {
        dispatch({ type: "statusReceived", status: event.data });
      } else if (event.event === "delta") {
        dispatch({ type: "deltaReceived", text: event.data.text });
      } else if (event.event === "metadata") {
        dispatch({ type: "metadataReceived", metadata: event.data });
      } else {
        dispatch({ type: "requestFailed", error: event.data });
        return;
      }
    }
    dispatch({ type: "requestCompleted" });
  } catch (error) {
    if (controller.signal.aborted) {
      dispatch({ type: "requestStopped" });
    } else {
      dispatch({
        type: "requestFailed",
        error: { code: "NETWORK_ERROR", message: "无法连接后端，请检查服务是否启动。" },
      });
    }
  } finally {
    controllerRef.current = null;
  }
}, [state.isStreaming]);

  const stop = useCallback(() => {
    controllerRef.current?.abort();
  }, []);

  const retry = useCallback(() => {
    if (state.lastQuestion) void send(state.lastQuestion);
  }, [send, state.lastQuestion]);

  const selectSource = useCallback((index: number | null) => {
    dispatch({ type: "sourceSelected", index });
  }, []);

  return { state, send, stop, retry, selectSource };
}
```

- [ ] **Step 5: Run reducer tests and frontend build**

Run:

```bash
cd frontend
npm test -- src/chat/reducer.test.ts
npm run build
```

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add frontend/src/chat
git commit -m "feat: manage streaming chat lifecycle"
```

---

### Task 10: Build the Chat Workspace Components

**Files:**
- Create: `frontend/src/components/Header.tsx`
- Create: `frontend/src/components/Welcome.tsx`
- Create: `frontend/src/components/MessageList.tsx`
- Create: `frontend/src/components/Composer.tsx`
- Create: `frontend/src/components/SourcePanel.tsx`
- Modify: `frontend/src/App.tsx`
- Create: `frontend/src/components/SourcePanel.test.tsx`
- Create: `frontend/src/App.test.tsx`

- [ ] **Step 1: Add failing source-panel interaction test**

Create:

```tsx
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { SourcePanel } from "./SourcePanel";

const source = {
  path: "knowledge_base/agent.md",
  title: "agent",
  chunk_id: "agent.md:0",
  excerpt: "LangGraph 使用状态图编排 Agent。",
};

describe("SourcePanel", () => {
  it("expands a source excerpt and selects it", async () => {
    const onSelect = vi.fn();
    render(
      <SourcePanel
        sources={[source]}
        selectedSource={null}
        onSelect={onSelect}
        open
        onClose={() => undefined}
      />,
    );

    await userEvent.click(screen.getByRole("button", { name: /agent/ }));

    expect(onSelect).toHaveBeenCalledWith(0);
    expect(screen.getByText(source.excerpt)).toBeVisible();
  });
});
```

- [ ] **Step 2: Add failing initial-app test**

Create:

```tsx
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import App from "./App";

vi.mock("./api/client", () => ({
  getHealth: vi.fn().mockResolvedValue({
    status: "ok",
    chat_model_ready: true,
    embedding_model_ready: true,
    vector_store_ready: true,
    chat_model: "deepseek-v4-flash",
  }),
  streamChat: vi.fn(),
}));

describe("App", () => {
  it("shows the welcome state and example questions", async () => {
    render(<App />);

    expect(await screen.findByText("Learning Agent")).toBeVisible();
    expect(screen.getByRole("button", { name: /解释 LangGraph/ })).toBeVisible();
  });
});
```

- [ ] **Step 3: Run component tests and verify failure**

Run:

```bash
cd frontend
npm test -- src/components/SourcePanel.test.tsx src/App.test.tsx
```

Expected: FAIL because components are not implemented.

- [ ] **Step 4: Implement focused components**

Implement these public contracts:

```tsx
// Header.tsx
type HeaderProps = {
  model: string;
  connected: boolean;
};

// Welcome.tsx
type WelcomeProps = {
  onExample: (question: string) => void;
};

// MessageList.tsx
type MessageListProps = {
  messages: ChatMessage[];
  status: StatusData | null;
  onRetry: () => void;
  onCitation: (index: number) => void;
};

// Composer.tsx
type ComposerProps = {
  disabled: boolean;
  streaming: boolean;
  onSend: (message: string) => void;
  onStop: () => void;
};

// SourcePanel.tsx
type SourcePanelProps = {
  sources: SourceReference[];
  selectedSource: number | null;
  onSelect: (index: number) => void;
  open: boolean;
  onClose: () => void;
};
```

Use Lucide icons for Send, Square, RefreshCw, BookOpen, X, and ChevronDown. Add `title` or accessible labels to icon-only buttons.

Use `ReactMarkdown` with `remarkGfm` in assistant messages:

```tsx
<ReactMarkdown remarkPlugins={[remarkGfm]}>
  {message.content}
</ReactMarkdown>
```

- [ ] **Step 5: Compose `App.tsx`**

`App` must:

- call `getHealth()` on mount;
- display connection/model status in `Header`;
- show `Welcome` only when there are no messages;
- show `SourcePanel` after metadata arrives;
- open a mobile source drawer from a “来源 N” button;
- pass retry/stop/send callbacks from `useChat`;
- keep API Key configuration out of the UI.

- [ ] **Step 6: Run component tests**

Run:

```bash
cd frontend
npm test -- src/components/SourcePanel.test.tsx src/App.test.tsx
```

Expected: PASS.

- [ ] **Step 7: Commit**

```bash
git add frontend/src/components frontend/src/App.tsx frontend/src/App.test.tsx
git commit -m "feat: build chat workspace components"
```

---

### Task 11: Quiet Professional Responsive Styling

**Files:**
- Replace: `frontend/src/index.css`
- Modify: `frontend/src/App.tsx`

- [ ] **Step 1: Define design tokens and stable layout dimensions**

Start `index.css` with:

```css
:root {
  color: #20282d;
  background: #edf0f2;
  font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
  font-synthesis: none;
  --surface: #ffffff;
  --surface-muted: #f7f8f8;
  --border: #dce1e3;
  --border-strong: #bcc5ca;
  --text-muted: #687572;
  --accent: #166b54;
  --accent-soft: #e6efec;
  --warning: #a16b12;
  --danger: #a33a32;
}

* {
  box-sizing: border-box;
}

body {
  margin: 0;
  min-width: 320px;
  min-height: 100vh;
}

button,
textarea {
  font: inherit;
}
```

- [ ] **Step 2: Implement the desktop workspace**

Use a full-height shell, not nested decorative cards:

```css
.app-shell {
  min-height: 100dvh;
  display: grid;
  grid-template-rows: 56px minmax(0, 1fr);
}

.workspace {
  min-height: 0;
  display: grid;
  grid-template-columns: minmax(0, 1fr) 360px;
  background: var(--surface);
  border-top: 1px solid var(--border);
}

.chat-column {
  min-width: 0;
  min-height: 0;
  display: grid;
  grid-template-rows: minmax(0, 1fr) auto;
}

.message-list {
  overflow-y: auto;
  padding: 28px clamp(20px, 6vw, 76px);
}
```

Cards use a maximum radius of `8px`. Buttons and tool controls use familiar Lucide icons. Do not introduce gradients, floating decorative shapes, or oversized marketing headings.

- [ ] **Step 3: Implement source selection and composer states**

Ensure:

- selected source uses accent border and subtle background;
- long paths wrap with `overflow-wrap: anywhere`;
- code blocks scroll horizontally;
- composer height remains stable as buttons change;
- stop and send buttons occupy the same fixed-size control slot;
- error messages use restrained red, not a full-page alert.

- [ ] **Step 4: Implement the mobile source drawer**

At `max-width: 820px`:

```css
@media (max-width: 820px) {
  .workspace {
    grid-template-columns: 1fr;
  }

  .source-panel {
    position: fixed;
    inset: auto 0 0;
    max-height: min(70dvh, 640px);
    transform: translateY(100%);
    transition: transform 180ms ease;
    border-top: 1px solid var(--border);
    box-shadow: 0 -12px 32px rgb(20 35 31 / 12%);
    z-index: 20;
  }

  .source-panel[data-open="true"] {
    transform: translateY(0);
  }

  .message-list {
    padding: 20px 16px;
  }
}
```

- [ ] **Step 5: Run frontend quality checks**

Run:

```bash
cd frontend
npm run lint
npm test
npm run build
```

Expected: all commands pass.

- [ ] **Step 6: Commit**

```bash
git add frontend/src/index.css frontend/src/App.tsx
git commit -m "style: add responsive learning workspace"
```

---

### Task 12: Full Integration Tests and Local Runtime Verification

**Files:**
- Modify: `tests/test_api_app.py`
- Modify: `frontend/src/App.test.tsx`
- No production file changes unless a verified defect is found

- [ ] **Step 1: Add backend no-source and safe-error coverage**

Add:

```python
def test_chat_stream_returns_empty_sources_without_fabrication():
    app = create_app(
        vector_store=InMemoryVectorStore(),
        chat_model=FakeChatModel(),
        chat_model_name="deepseek-v4-flash",
    )
    response = TestClient(app).post("/chat/stream", json={"message": "普通问题"})

    assert '"sources":[]' in response.text


class FailingChatModel:
    async def astream(self, prompt: str):
        raise RuntimeError("secret token in internal failure")
        yield


def test_chat_stream_hides_internal_errors():
    app = create_app(
        vector_store=InMemoryVectorStore(),
        chat_model=FailingChatModel(),
    )
    response = TestClient(app).post("/chat/stream", json={"message": "你好"})

    assert "event: error" in response.text
    assert "secret token" not in response.text
```

- [ ] **Step 2: Add frontend error and no-source coverage**

Mock `streamChat` to yield an error event and assert the original question plus retry button remain visible. Mock metadata with `sources: []` and assert the no-source message appears instead of a source card.

- [ ] **Step 3: Run all automated checks**

Run:

```bash
.venv/bin/python -m pytest -q
cd frontend
npm run lint
npm test
npm run build
```

Expected: all commands pass with zero failures.

- [ ] **Step 4: Create a secure local `.env`**

Copy:

```bash
cp .env.example .env
```

The user opens `.env` locally and fills the empty value on this line:

```text
DEEPSEEK_API_KEY=
```

Never paste the value into logs, tests, screenshots, commits, or chat.

- [ ] **Step 5: Start the backend and index the knowledge base**

Run in terminal 1:

```bash
source .venv/bin/activate
uvicorn learning_agent.api.app:app --reload --port 8000
```

Run in terminal 2:

```bash
curl -s -X POST http://127.0.0.1:8000/documents/index
```

Expected: JSON reports at least one indexed Markdown file, at least one chunk, and `BAAI/bge-small-zh-v1.5`.

- [ ] **Step 6: Start the frontend**

Run in terminal 3:

```bash
cd frontend
npm run dev -- --host 127.0.0.1
```

Expected: Vite prints a local URL, normally `http://127.0.0.1:5173`.

- [ ] **Step 7: Perform browser verification**

Use Playwright/in-app browser at desktop `1440x900` and mobile `390x844`:

1. Confirm welcome examples and connected model status.
2. Ask “根据我的笔记解释 LangGraph，并给一个例子”。
3. Confirm retrieval and generation status appear before completion.
4. Confirm multiple answer fragments arrive over time.
5. Confirm Markdown renders.
6. Confirm source cards show path, chunk ID, and excerpt.
7. Confirm clicking a citation/source highlights the matching card.
8. Confirm stop and retry controls are operable.
9. Confirm mobile source drawer opens and closes.
10. Confirm no text or controls overlap.

- [ ] **Step 8: Scan for secrets and generated artifacts**

Run:

```bash
rg -n "sk-[A-Za-z0-9_-]{12,}" . \
  --hidden -g '!.git/**' -g '!.venv/**' -g '!frontend/node_modules/**' -g '!.env'
git status --short
```

Expected: no key output. Only intentional source/doc changes are present; `.env`, model cache, `.data`, `node_modules`, and `dist` are absent from Git status.

- [ ] **Step 9: Commit any test-only additions**

```bash
git add tests/test_api_app.py frontend/src/App.test.tsx
git commit -m "test: cover chat integration states"
```

---

### Task 13: Documentation and Final Verification

**Files:**
- Modify: `README.md`
- Create: `docs/learning/web-chat-flow.zh.md`

- [ ] **Step 1: Update README setup instructions**

Document:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env

cd frontend
npm install
```

Explain that:

- the user must create a new DeepSeek Key and put it only in `.env`;
- the first index run downloads the local BGE model;
- backend and frontend run in separate terminals;
- `POST /documents/index` must be called after notes change;
- Docker is intentionally deferred.

- [ ] **Step 2: Add a Chinese code-flow guide**

Create `docs/learning/web-chat-flow.zh.md` with these exact sections:

```markdown
# Web 聊天展示版代码流程

## 1. 从浏览器到 FastAPI
## 2. POST SSE 为什么不用 EventSource
## 3. Agent 如何准备检索和工具上下文
## 4. DeepSeek Token 如何变成 delta 事件
## 5. React reducer 如何合并流式状态
## 6. 引用编号如何映射到来源卡片
## 7. BGE 与 Milvus Lite 的职责
## 8. 错误、停止和重试流程
## 9. 推荐阅读顺序
## 10. 下一步练习
```

Include Mermaid sequence diagrams for the chat stream and indexing flow. Link this guide from `README.md`.

- [ ] **Step 3: Run final automated verification**

Run:

```bash
.venv/bin/python -m pytest -q
cd frontend
npm run lint
npm test
npm run build
```

Expected: all checks pass.

- [ ] **Step 4: Verify documentation commands**

From a clean shell, verify every documented command is syntactically correct and points to existing paths. Do not remove the active `.venv` or downloaded model cache during this check.

- [ ] **Step 5: Final secret scan**

Run:

```bash
rg -n "sk-[A-Za-z0-9_-]{12,}" . \
  --hidden -g '!.git/**' -g '!.venv/**' -g '!frontend/node_modules/**' -g '!.env'
```

Expected: no output.

- [ ] **Step 6: Commit**

```bash
git add README.md docs/learning/web-chat-flow.zh.md
git commit -m "docs: explain web chat workflow"
```

- [ ] **Step 7: Review branch completion**

Run:

```bash
git status --short --branch
git log --oneline --decorate -15
```

Expected: clean worktree, with the feature commits listed in task order. Then use the `finishing-a-development-branch` skill to choose push/PR/merge handling.
