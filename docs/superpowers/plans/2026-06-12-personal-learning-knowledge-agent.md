# Personal Learning Knowledge Agent Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a runnable Python backend for a personal learning knowledge-base Agent with FastAPI, SSE streaming, LangChain/LangGraph orchestration, RAG over Markdown notes, Milvus Lite vector storage, and deterministic tests.

**Architecture:** The project is split into API, configuration, knowledge, tools, LLM, and agent modules. Deterministic functions are implemented and tested first; LangChain, LangGraph, and Milvus integrations are wrapped behind small interfaces so the learning path stays readable and tests remain stable.

**Tech Stack:** Python 3.11+, FastAPI, Uvicorn, Pydantic Settings, LangChain, LangChain OpenAI, LangGraph, Milvus Lite, pymilvus, pytest, httpx, python-dotenv.

---

## File Structure

- Create `pyproject.toml`: project metadata, dependencies, pytest config.
- Create `.env.example`: local environment variables.
- Create `README.md`: setup, indexing, chat usage, learning guide.
- Create `knowledge_base/README.md`: sample Markdown note.
- Create `src/learning_agent/config.py`: centralized settings.
- Create `src/learning_agent/api/schemas.py`: Pydantic request/response models.
- Create `src/learning_agent/api/sse.py`: SSE event formatting.
- Create `src/learning_agent/api/app.py`: FastAPI app and endpoints.
- Create `src/learning_agent/knowledge/documents.py`: Markdown discovery and chunking.
- Create `src/learning_agent/knowledge/indexer.py`: indexing service.
- Create `src/learning_agent/knowledge/retriever.py`: vector-store retrieval service.
- Create `src/learning_agent/tools/calculator.py`: safe arithmetic tool.
- Create `src/learning_agent/tools/study_plan.py`: deterministic study-plan tool.
- Create `src/learning_agent/tools/learning_notes.py`: retrieval tool wrapper.
- Create `src/learning_agent/llm/factory.py`: chat and embedding model factories.
- Create `src/learning_agent/agent/state.py`: LangGraph state types.
- Create `src/learning_agent/agent/prompts.py`: prompt templates.
- Create `src/learning_agent/agent/graph.py`: LangGraph workflow.
- Create tests under `tests/`: deterministic coverage for each module.

## Task 1: Project Skeleton And Configuration

**Files:**
- Create: `pyproject.toml`
- Create: `.env.example`
- Create: `src/learning_agent/__init__.py`
- Create: `src/learning_agent/config.py`
- Test: `tests/test_config.py`

- [ ] **Step 1: Write the failing config tests**

```python
# tests/test_config.py
from pathlib import Path

from learning_agent.config import Settings


def test_settings_have_learning_agent_defaults(tmp_path: Path):
    settings = Settings(openai_api_key="test-key", data_dir=tmp_path / "data")

    assert settings.app_name == "Personal Learning Knowledge Agent"
    assert settings.knowledge_base_dir == Path("knowledge_base")
    assert settings.milvus_collection == "learning_notes"
    assert settings.chat_model == "gpt-4.1-mini"
    assert settings.embedding_model == "text-embedding-3-small"


def test_settings_detect_api_key_readiness(tmp_path: Path):
    ready = Settings(openai_api_key="test-key", data_dir=tmp_path / "data")
    missing = Settings(openai_api_key="", data_dir=tmp_path / "data")

    assert ready.has_openai_api_key is True
    assert missing.has_openai_api_key is False
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_config.py -v`

Expected: FAIL because `learning_agent.config` does not exist.

- [ ] **Step 3: Add project metadata and dependencies**

```toml
# pyproject.toml
[project]
name = "agent-learn"
version = "0.1.0"
description = "Personal learning knowledge-base Agent built with FastAPI, LangChain, LangGraph, and Milvus Lite."
requires-python = ">=3.11"
dependencies = [
  "fastapi>=0.115.0",
  "uvicorn[standard]>=0.30.0",
  "pydantic-settings>=2.4.0",
  "python-dotenv>=1.0.1",
  "langchain>=0.2.14",
  "langchain-community>=0.2.12",
  "langchain-openai>=0.1.22",
  "langgraph>=0.2.14",
  "pymilvus>=2.4.6",
  "milvus-lite>=2.4.10",
]

[project.optional-dependencies]
dev = [
  "pytest>=8.3.2",
  "httpx>=0.27.0",
]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["src/learning_agent"]

[tool.pytest.ini_options]
testpaths = ["tests"]
pythonpath = ["src"]
```

```text
# .env.example
OPENAI_API_KEY=
CHAT_MODEL=gpt-4.1-mini
EMBEDDING_MODEL=text-embedding-3-small
KNOWLEDGE_BASE_DIR=knowledge_base
DATA_DIR=.data
MILVUS_COLLECTION=learning_notes
```

- [ ] **Step 4: Implement settings**

```python
# src/learning_agent/__init__.py
"""Personal learning knowledge-base Agent."""
```

```python
# src/learning_agent/config.py
from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Personal Learning Knowledge Agent"
    openai_api_key: str = Field(default="", validation_alias="OPENAI_API_KEY")
    chat_model: str = Field(default="gpt-4.1-mini", validation_alias="CHAT_MODEL")
    embedding_model: str = Field(default="text-embedding-3-small", validation_alias="EMBEDDING_MODEL")
    knowledge_base_dir: Path = Field(default=Path("knowledge_base"), validation_alias="KNOWLEDGE_BASE_DIR")
    data_dir: Path = Field(default=Path(".data"), validation_alias="DATA_DIR")
    milvus_collection: str = Field(default="learning_notes", validation_alias="MILVUS_COLLECTION")

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @property
    def has_openai_api_key(self) -> bool:
        return bool(self.openai_api_key.strip())

    @property
    def milvus_db_path(self) -> Path:
        return self.data_dir / "milvus_lite.db"


@lru_cache
def get_settings() -> Settings:
    return Settings()
```

- [ ] **Step 5: Run test to verify it passes**

Run: `pytest tests/test_config.py -v`

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add pyproject.toml .env.example src/learning_agent/__init__.py src/learning_agent/config.py tests/test_config.py
git commit -m "feat: add project configuration"
```

## Task 2: API Schemas And SSE Formatting

**Files:**
- Create: `src/learning_agent/api/__init__.py`
- Create: `src/learning_agent/api/schemas.py`
- Create: `src/learning_agent/api/sse.py`
- Test: `tests/test_api_schemas.py`
- Test: `tests/test_sse.py`

- [ ] **Step 1: Write failing schema and SSE tests**

```python
# tests/test_api_schemas.py
import pytest
from pydantic import ValidationError

from learning_agent.api.schemas import ChatRequest, IndexResult, SourceReference


def test_chat_request_rejects_blank_message():
    with pytest.raises(ValidationError):
        ChatRequest(message="   ")


def test_index_result_shape():
    result = IndexResult(files_indexed=2, chunks_indexed=7, message="Indexed 2 files")
    assert result.files_indexed == 2
    assert result.chunks_indexed == 7
    assert result.message == "Indexed 2 files"


def test_source_reference_keeps_path_and_chunk_id():
    source = SourceReference(path="knowledge_base/python.md", title="Python", chunk_id="python.md:0")
    assert source.path == "knowledge_base/python.md"
    assert source.chunk_id == "python.md:0"
```

```python
# tests/test_sse.py
from learning_agent.api.sse import format_sse


def test_format_sse_with_event_and_json_data():
    event = format_sse("delta", {"text": "hello"})
    assert event == 'event: delta\ndata: {"text":"hello"}\n\n'


def test_format_sse_escapes_multiline_string_data():
    event = format_sse("delta", {"text": "hello\nworld"})
    assert event.startswith("event: delta\n")
    assert '"hello\\nworld"' in event
    assert event.endswith("\n\n")
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_api_schemas.py tests/test_sse.py -v`

Expected: FAIL because `learning_agent.api` modules do not exist.

- [ ] **Step 3: Implement schemas and SSE formatter**

```python
# src/learning_agent/api/__init__.py
"""FastAPI layer for the learning Agent."""
```

```python
# src/learning_agent/api/schemas.py
from pydantic import BaseModel, Field, field_validator


class ChatRequest(BaseModel):
    message: str = Field(min_length=1)
    session_id: str | None = None

    @field_validator("message")
    @classmethod
    def message_must_not_be_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("message must not be blank")
        return value


class SourceReference(BaseModel):
    path: str
    title: str | None = None
    chunk_id: str


class IndexResult(BaseModel):
    files_indexed: int
    chunks_indexed: int
    message: str


class AgentResponseMetadata(BaseModel):
    sources: list[SourceReference] = Field(default_factory=list)
    tools_used: list[str] = Field(default_factory=list)
```

```python
# src/learning_agent/api/sse.py
import json
from typing import Any


def format_sse(event: str, data: dict[str, Any]) -> str:
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return f"event: {event}\ndata: {payload}\n\n"
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_api_schemas.py tests/test_sse.py -v`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/learning_agent/api tests/test_api_schemas.py tests/test_sse.py
git commit -m "feat: add api schemas and sse formatting"
```

## Task 3: Markdown Document Discovery And Chunking

**Files:**
- Create: `src/learning_agent/knowledge/__init__.py`
- Create: `src/learning_agent/knowledge/documents.py`
- Test: `tests/test_documents.py`

- [ ] **Step 1: Write failing document tests**

```python
# tests/test_documents.py
from pathlib import Path

from learning_agent.knowledge.documents import DocumentChunk, discover_markdown_files, load_and_chunk_markdown


def test_discover_markdown_files_recursively(tmp_path: Path):
    (tmp_path / "python.md").write_text("# Python\n", encoding="utf-8")
    nested = tmp_path / "agents"
    nested.mkdir()
    (nested / "langgraph.md").write_text("# LangGraph\n", encoding="utf-8")
    (tmp_path / "ignore.txt").write_text("ignore", encoding="utf-8")

    files = discover_markdown_files(tmp_path)

    assert [path.name for path in files] == ["langgraph.md", "python.md"]


def test_load_and_chunk_markdown_preserves_metadata(tmp_path: Path):
    note = tmp_path / "python.md"
    note.write_text("# Python\n\n" + "Agent development basics. " * 80, encoding="utf-8")

    chunks = load_and_chunk_markdown(tmp_path, chunk_size=120, chunk_overlap=20)

    assert chunks
    assert all(isinstance(chunk, DocumentChunk) for chunk in chunks)
    assert chunks[0].source_path == "python.md"
    assert chunks[0].chunk_id == "python.md:0"
    assert "Python" in chunks[0].text
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_documents.py -v`

Expected: FAIL because `learning_agent.knowledge.documents` does not exist.

- [ ] **Step 3: Implement document loading and chunking**

```python
# src/learning_agent/knowledge/__init__.py
"""Knowledge-base loading, indexing, and retrieval."""
```

```python
# src/learning_agent/knowledge/documents.py
from dataclasses import dataclass
from pathlib import Path

from langchain_text_splitters import RecursiveCharacterTextSplitter


@dataclass(frozen=True)
class DocumentChunk:
    text: str
    source_path: str
    chunk_id: str


def discover_markdown_files(root: Path) -> list[Path]:
    if not root.exists():
        return []
    return sorted(path for path in root.rglob("*.md") if path.is_file())


def load_and_chunk_markdown(root: Path, chunk_size: int = 800, chunk_overlap: int = 120) -> list[DocumentChunk]:
    splitter = RecursiveCharacterTextSplitter(chunk_size=chunk_size, chunk_overlap=chunk_overlap)
    chunks: list[DocumentChunk] = []

    for file_path in discover_markdown_files(root):
        relative_path = file_path.relative_to(root).as_posix()
        text = file_path.read_text(encoding="utf-8")
        for index, chunk_text in enumerate(splitter.split_text(text)):
            clean_text = chunk_text.strip()
            if clean_text:
                chunks.append(DocumentChunk(text=clean_text, source_path=relative_path, chunk_id=f"{relative_path}:{index}"))

    return chunks
```

- [ ] **Step 4: Add missing dependency if needed**

If `RecursiveCharacterTextSplitter` import fails, add this dependency to `pyproject.toml`:

```toml
"langchain-text-splitters>=0.2.2",
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `pytest tests/test_documents.py -v`

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add pyproject.toml src/learning_agent/knowledge tests/test_documents.py
git commit -m "feat: load and chunk markdown notes"
```

## Task 4: Deterministic Tools

**Files:**
- Create: `src/learning_agent/tools/__init__.py`
- Create: `src/learning_agent/tools/calculator.py`
- Create: `src/learning_agent/tools/study_plan.py`
- Test: `tests/test_calculator.py`
- Test: `tests/test_study_plan.py`

- [ ] **Step 1: Write failing tool tests**

```python
# tests/test_calculator.py
import pytest

from learning_agent.tools.calculator import calculate


def test_calculate_simple_expression():
    assert calculate("2 + 3 * 4") == "14"


def test_calculate_rejects_function_calls():
    with pytest.raises(ValueError, match="Unsupported expression"):
        calculate("__import__('os').system('pwd')")
```

```python
# tests/test_study_plan.py
from learning_agent.tools.study_plan import create_study_plan


def test_create_study_plan_returns_numbered_days():
    plan = create_study_plan("学习 LangGraph", days=3)

    assert plan.goal == "学习 LangGraph"
    assert [item.day for item in plan.items] == [1, 2, 3]
    assert all("学习 LangGraph" in item.focus for item in plan.items)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_calculator.py tests/test_study_plan.py -v`

Expected: FAIL because tool modules do not exist.

- [ ] **Step 3: Implement safe calculator and study-plan tool**

```python
# src/learning_agent/tools/__init__.py
"""Deterministic tools callable by the Agent."""
```

```python
# src/learning_agent/tools/calculator.py
import ast
import operator


_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}


def _eval_node(node: ast.AST) -> int | float:
    if isinstance(node, ast.Expression):
        return _eval_node(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, int | float):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _OPERATORS:
        return _OPERATORS[type(node.op)](_eval_node(node.left), _eval_node(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _OPERATORS:
        return _OPERATORS[type(node.op)](_eval_node(node.operand))
    raise ValueError("Unsupported expression")


def calculate(expression: str) -> str:
    tree = ast.parse(expression, mode="eval")
    result = _eval_node(tree)
    if isinstance(result, float) and result.is_integer():
        return str(int(result))
    return str(result)
```

```python
# src/learning_agent/tools/study_plan.py
from pydantic import BaseModel, Field


class StudyPlanItem(BaseModel):
    day: int
    focus: str
    task: str


class StudyPlan(BaseModel):
    goal: str
    items: list[StudyPlanItem] = Field(default_factory=list)


def create_study_plan(goal: str, days: int = 7) -> StudyPlan:
    if days < 1 or days > 30:
        raise ValueError("days must be between 1 and 30")

    items = [
        StudyPlanItem(
            day=day,
            focus=f"{goal} - 第 {day} 天",
            task=f"阅读相关笔记，整理 3 个关键概念，并完成 1 个小练习。",
        )
        for day in range(1, days + 1)
    ]
    return StudyPlan(goal=goal, items=items)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_calculator.py tests/test_study_plan.py -v`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/learning_agent/tools tests/test_calculator.py tests/test_study_plan.py
git commit -m "feat: add deterministic agent tools"
```

## Task 5: Retrieval Abstractions And Indexing Service

**Files:**
- Create: `src/learning_agent/knowledge/retriever.py`
- Create: `src/learning_agent/knowledge/indexer.py`
- Create: `src/learning_agent/tools/learning_notes.py`
- Test: `tests/test_retriever.py`
- Test: `tests/test_indexer.py`

- [ ] **Step 1: Write failing retriever and indexer tests**

```python
# tests/test_retriever.py
from learning_agent.knowledge.documents import DocumentChunk
from learning_agent.knowledge.retriever import InMemoryVectorStore, RetrievedChunk


def test_in_memory_vector_store_returns_matching_chunks():
    store = InMemoryVectorStore()
    store.add_chunks([DocumentChunk(text="LangGraph 用状态图编排 Agent", source_path="agent.md", chunk_id="agent.md:0")])

    results = store.search("LangGraph", limit=3)

    assert results == [
        RetrievedChunk(text="LangGraph 用状态图编排 Agent", source_path="agent.md", chunk_id="agent.md:0", score=1.0)
    ]
```

```python
# tests/test_indexer.py
from pathlib import Path

from learning_agent.knowledge.indexer import index_markdown_directory
from learning_agent.knowledge.retriever import InMemoryVectorStore


def test_index_markdown_directory_writes_chunks(tmp_path: Path):
    kb = tmp_path / "knowledge_base"
    kb.mkdir()
    (kb / "agent.md").write_text("# Agent\n\nLangGraph 编排 Agent。", encoding="utf-8")
    store = InMemoryVectorStore()

    result = index_markdown_directory(kb, store)

    assert result.files_indexed == 1
    assert result.chunks_indexed == 1
    assert store.search("LangGraph", limit=1)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_retriever.py tests/test_indexer.py -v`

Expected: FAIL because retriever and indexer modules do not exist.

- [ ] **Step 3: Implement testable vector-store abstraction and indexer**

```python
# src/learning_agent/knowledge/retriever.py
from dataclasses import dataclass
from typing import Protocol

from learning_agent.knowledge.documents import DocumentChunk


@dataclass(frozen=True)
class RetrievedChunk:
    text: str
    source_path: str
    chunk_id: str
    score: float


class VectorStore(Protocol):
    def add_chunks(self, chunks: list[DocumentChunk]) -> None: ...
    def search(self, query: str, limit: int = 4) -> list[RetrievedChunk]: ...


class InMemoryVectorStore:
    def __init__(self) -> None:
        self._chunks: list[DocumentChunk] = []

    def add_chunks(self, chunks: list[DocumentChunk]) -> None:
        self._chunks.extend(chunks)

    def search(self, query: str, limit: int = 4) -> list[RetrievedChunk]:
        query_terms = {term.lower() for term in query.split() if term.strip()}
        scored: list[RetrievedChunk] = []
        for chunk in self._chunks:
            text_lower = chunk.text.lower()
            score = 1.0 if any(term in text_lower for term in query_terms) else 0.0
            if score > 0:
                scored.append(RetrievedChunk(chunk.text, chunk.source_path, chunk.chunk_id, score))
        return scored[:limit]
```

```python
# src/learning_agent/knowledge/indexer.py
from pathlib import Path

from learning_agent.api.schemas import IndexResult
from learning_agent.knowledge.documents import discover_markdown_files, load_and_chunk_markdown
from learning_agent.knowledge.retriever import VectorStore


def index_markdown_directory(root: Path, vector_store: VectorStore) -> IndexResult:
    files = discover_markdown_files(root)
    chunks = load_and_chunk_markdown(root)
    vector_store.add_chunks(chunks)
    return IndexResult(
        files_indexed=len(files),
        chunks_indexed=len(chunks),
        message=f"Indexed {len(files)} files into {len(chunks)} chunks",
    )
```

```python
# src/learning_agent/tools/learning_notes.py
from learning_agent.knowledge.retriever import RetrievedChunk, VectorStore


def search_learning_notes(query: str, vector_store: VectorStore, limit: int = 4) -> list[RetrievedChunk]:
    return vector_store.search(query, limit=limit)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_retriever.py tests/test_indexer.py -v`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/learning_agent/knowledge/retriever.py src/learning_agent/knowledge/indexer.py src/learning_agent/tools/learning_notes.py tests/test_retriever.py tests/test_indexer.py
git commit -m "feat: add knowledge indexing services"
```

## Task 6: LLM Factory And Milvus Runtime Store

**Files:**
- Create: `src/learning_agent/llm/__init__.py`
- Create: `src/learning_agent/llm/factory.py`
- Modify: `src/learning_agent/knowledge/retriever.py`
- Test: `tests/test_llm_factory.py`

- [ ] **Step 1: Write failing LLM factory tests**

```python
# tests/test_llm_factory.py
from pathlib import Path

from learning_agent.config import Settings
from learning_agent.llm.factory import build_milvus_uri


def test_build_milvus_uri_uses_settings_db_path(tmp_path: Path):
    settings = Settings(openai_api_key="test-key", data_dir=tmp_path / "data")

    assert build_milvus_uri(settings) == str(tmp_path / "data" / "milvus_lite.db")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_llm_factory.py -v`

Expected: FAIL because `learning_agent.llm.factory` does not exist.

- [ ] **Step 3: Implement LLM factory helpers**

```python
# src/learning_agent/llm/__init__.py
"""LLM and embedding model factories."""
```

```python
# src/learning_agent/llm/factory.py
from langchain_openai import ChatOpenAI, OpenAIEmbeddings

from learning_agent.config import Settings


def build_chat_model(settings: Settings) -> ChatOpenAI:
    return ChatOpenAI(model=settings.chat_model, api_key=settings.openai_api_key, streaming=True)


def build_embeddings(settings: Settings) -> OpenAIEmbeddings:
    return OpenAIEmbeddings(model=settings.embedding_model, api_key=settings.openai_api_key)


def build_milvus_uri(settings: Settings) -> str:
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    return str(settings.milvus_db_path)
```

- [ ] **Step 4: Add Milvus vector-store runtime wrapper**

Append this class to `src/learning_agent/knowledge/retriever.py`:

```python
class MilvusVectorStore:
    def __init__(self, vector_store) -> None:
        self._vector_store = vector_store

    def add_chunks(self, chunks: list[DocumentChunk]) -> None:
        texts = [chunk.text for chunk in chunks]
        metadatas = [{"source_path": chunk.source_path, "chunk_id": chunk.chunk_id} for chunk in chunks]
        if texts:
            self._vector_store.add_texts(texts=texts, metadatas=metadatas)

    def search(self, query: str, limit: int = 4) -> list[RetrievedChunk]:
        docs_with_scores = self._vector_store.similarity_search_with_score(query, k=limit)
        return [
            RetrievedChunk(
                text=doc.page_content,
                source_path=str(doc.metadata.get("source_path", "")),
                chunk_id=str(doc.metadata.get("chunk_id", "")),
                score=float(score),
            )
            for doc, score in docs_with_scores
        ]
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `pytest tests/test_llm_factory.py tests/test_retriever.py -v`

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add src/learning_agent/llm src/learning_agent/knowledge/retriever.py tests/test_llm_factory.py
git commit -m "feat: add llm factories and milvus store wrapper"
```

## Task 7: Agent State, Prompts, And Routing Helpers

**Files:**
- Create: `src/learning_agent/agent/__init__.py`
- Create: `src/learning_agent/agent/state.py`
- Create: `src/learning_agent/agent/prompts.py`
- Create: `src/learning_agent/agent/graph.py`
- Test: `tests/test_agent_routing.py`

- [ ] **Step 1: Write failing routing tests**

```python
# tests/test_agent_routing.py
from learning_agent.agent.graph import choose_tools


def test_choose_tools_for_note_question():
    assert choose_tools("根据我的 Python 笔记解释装饰器") == ["search_learning_notes"]


def test_choose_tools_for_study_plan():
    assert choose_tools("帮我制定 7 天 LangGraph 学习计划") == ["search_learning_notes", "create_study_plan"]


def test_choose_tools_for_calculation():
    assert choose_tools("计算 12 * 8") == ["calculate"]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_agent_routing.py -v`

Expected: FAIL because Agent modules do not exist.

- [ ] **Step 3: Implement state, prompt, and routing helper**

```python
# src/learning_agent/agent/__init__.py
"""LangGraph Agent orchestration."""
```

```python
# src/learning_agent/agent/state.py
from typing import TypedDict

from learning_agent.knowledge.retriever import RetrievedChunk


class AgentState(TypedDict, total=False):
    message: str
    selected_tools: list[str]
    retrieved_chunks: list[RetrievedChunk]
    answer: str
    tools_used: list[str]
```

```python
# src/learning_agent/agent/prompts.py
SYSTEM_PROMPT = """你是一个个人学习教练 Agent。

行为要求：
1. 用通俗语言解释概念。
2. 如果使用了用户知识库内容，必须引用来源文件。
3. 如果知识库没有支持材料，要明确说明。
4. 给出短小、可执行的学习建议。
5. 不要把没有引用的外部推断伪装成来自用户笔记的内容。
"""


def build_answer_prompt(message: str, context: str) -> str:
    return f"""{SYSTEM_PROMPT}

用户问题：
{message}

可用知识库上下文：
{context if context else "没有检索到相关知识库内容。"}

请给出回答：
"""
```

```python
# src/learning_agent/agent/graph.py
from learning_agent.agent.state import AgentState


def choose_tools(message: str) -> list[str]:
    normalized = message.lower()
    tools: list[str] = []
    if any(keyword in normalized for keyword in ["笔记", "知识库", "根据我的", "markdown", "langgraph", "python"]):
        tools.append("search_learning_notes")
    if any(keyword in normalized for keyword in ["计划", "学习路线", "一周", "7 天", "七天"]):
        if "search_learning_notes" not in tools:
            tools.append("search_learning_notes")
        tools.append("create_study_plan")
    if any(keyword in normalized for keyword in ["计算", "+", "-", "*", "/", "乘以", "除以"]):
        tools = ["calculate"]
    return tools


def route_tools(state: AgentState) -> AgentState:
    return {**state, "selected_tools": choose_tools(state["message"])}
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_agent_routing.py -v`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/learning_agent/agent tests/test_agent_routing.py
git commit -m "feat: add agent state prompts and routing"
```

## Task 8: LangGraph Workflow

**Files:**
- Modify: `src/learning_agent/agent/graph.py`
- Test: `tests/test_agent_graph.py`

- [ ] **Step 1: Write failing graph test with fake model and store**

```python
# tests/test_agent_graph.py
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_agent_graph.py -v`

Expected: FAIL because `run_learning_agent` does not exist.

- [ ] **Step 3: Implement graph nodes and runner**

Append this implementation to `src/learning_agent/agent/graph.py`:

```python
from typing import Any

from langgraph.graph import END, StateGraph

from learning_agent.agent.prompts import build_answer_prompt
from learning_agent.knowledge.retriever import VectorStore
from learning_agent.tools.calculator import calculate
from learning_agent.tools.learning_notes import search_learning_notes
from learning_agent.tools.study_plan import create_study_plan


def _run_tools(state: AgentState, vector_store: VectorStore) -> AgentState:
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

    return {**state, "retrieved_chunks": retrieved_chunks, "tools_used": tools_used, "tool_answer_parts": answer_parts}


def _answer(state: AgentState, chat_model: Any) -> AgentState:
    chunks = state.get("retrieved_chunks", [])
    context = "\n\n".join(f"来源：{chunk.source_path}\n{chunk.text}" for chunk in chunks)
    prompt = build_answer_prompt(state["message"], context)
    response = chat_model.invoke(prompt)
    content = response.content if hasattr(response, "content") else str(response)
    return {**state, "answer": content}


def build_graph(vector_store: VectorStore, chat_model: Any):
    graph = StateGraph(AgentState)
    graph.add_node("route_tools", route_tools)
    graph.add_node("run_tools", lambda state: _run_tools(state, vector_store))
    graph.add_node("answer", lambda state: _answer(state, chat_model))
    graph.set_entry_point("route_tools")
    graph.add_edge("route_tools", "run_tools")
    graph.add_edge("run_tools", "answer")
    graph.add_edge("answer", END)
    return graph.compile()


def run_learning_agent(message: str, vector_store: VectorStore, chat_model: Any) -> AgentState:
    app = build_graph(vector_store, chat_model)
    return app.invoke({"message": message})
```

- [ ] **Step 4: Run graph tests**

Run: `pytest tests/test_agent_graph.py tests/test_agent_routing.py -v`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/learning_agent/agent/graph.py tests/test_agent_graph.py
git commit -m "feat: add langgraph learning agent workflow"
```

## Task 9: FastAPI App And Endpoints

**Files:**
- Create: `src/learning_agent/api/app.py`
- Test: `tests/test_api_app.py`

- [ ] **Step 1: Write failing API tests**

```python
# tests/test_api_app.py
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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_api_app.py -v`

Expected: FAIL because `learning_agent.api.app` does not exist.

- [ ] **Step 3: Implement FastAPI app**

```python
# src/learning_agent/api/app.py
from collections.abc import Iterator
from typing import Any

from fastapi import FastAPI
from fastapi.responses import StreamingResponse

from learning_agent.agent.graph import run_learning_agent
from learning_agent.api.schemas import ChatRequest
from learning_agent.api.sse import format_sse
from learning_agent.config import get_settings
from learning_agent.knowledge.indexer import index_markdown_directory
from learning_agent.knowledge.retriever import InMemoryVectorStore, VectorStore


def create_app(vector_store: VectorStore | None = None, chat_model: Any | None = None, has_api_key: bool | None = None) -> FastAPI:
    settings = get_settings()
    store = vector_store or InMemoryVectorStore()
    app = FastAPI(title=settings.app_name)
    api_key_ready = settings.has_openai_api_key if has_api_key is None else has_api_key

    @app.get("/health")
    def health() -> dict[str, object]:
        return {"status": "ok", "has_openai_api_key": api_key_ready}

    @app.post("/documents/index")
    def index_documents():
        return index_markdown_directory(settings.knowledge_base_dir, store)

    @app.post("/chat/stream")
    def chat_stream(request: ChatRequest) -> StreamingResponse:
        def events() -> Iterator[str]:
            try:
                if chat_model is None:
                    yield format_sse("error", {"message": "chat model is not configured"})
                    return
                result = run_learning_agent(request.message, store, chat_model)
                yield format_sse("delta", {"text": result.get("answer", "")})
                sources = [
                    {"path": chunk.source_path, "title": None, "chunk_id": chunk.chunk_id}
                    for chunk in result.get("retrieved_chunks", [])
                ]
                yield format_sse("metadata", {"sources": sources, "tools_used": result.get("tools_used", [])})
            except Exception as exc:
                yield format_sse("error", {"message": str(exc)})

        return StreamingResponse(events(), media_type="text/event-stream")

    return app


app = create_app()
```

- [ ] **Step 4: Run API tests**

Run: `pytest tests/test_api_app.py -v`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/learning_agent/api/app.py tests/test_api_app.py
git commit -m "feat: expose learning agent api"
```

## Task 10: Runtime Wiring, Sample Notes, And README

**Files:**
- Modify: `src/learning_agent/api/app.py`
- Create: `knowledge_base/README.md`
- Create: `README.md`
- Test: full test suite

- [ ] **Step 1: Wire production dependencies in app factory**

Modify `src/learning_agent/api/app.py` so default runtime uses OpenAI embeddings and Milvus when an API key is configured:

```python
from langchain_community.vectorstores import Milvus

from learning_agent.llm.factory import build_chat_model, build_embeddings, build_milvus_uri
from learning_agent.knowledge.retriever import MilvusVectorStore
```

Inside `create_app`, replace the default `store` and `chat_model` setup with:

```python
    if vector_store is None and settings.has_openai_api_key:
        raw_store = Milvus(
            embedding_function=build_embeddings(settings),
            collection_name=settings.milvus_collection,
            connection_args={"uri": build_milvus_uri(settings)},
            auto_id=True,
        )
        store = MilvusVectorStore(raw_store)
    else:
        store = vector_store or InMemoryVectorStore()

    model = chat_model
    if model is None and settings.has_openai_api_key:
        model = build_chat_model(settings)
```

Then in `chat_stream`, call `run_learning_agent(request.message, store, model)` and check `model is None`.

- [ ] **Step 2: Add sample knowledge-base note**

```markdown
# knowledge_base/README.md

# Agent 学习笔记示例

## LangGraph

LangGraph 用状态图描述 Agent 工作流。一个节点负责一个明确步骤，例如路由、检索、调用工具或生成回答。

## RAG

RAG 的核心流程是：加载文档、切分文本、生成向量、检索相关上下文，然后把上下文交给模型生成答案。

## Tool Calling

工具调用让 Agent 可以执行受控动作，例如搜索笔记、生成学习计划或计算表达式。
```

- [ ] **Step 3: Add README**

```markdown
# Personal Learning Knowledge Agent

这是一个用于学习 Agent 开发的 Python 项目，主题是个人学习知识库 Agent。

## 技术栈

- FastAPI：后端接口
- SSE：流式输出
- LangChain：文档、Prompt、Retriever、工具封装
- LangGraph：Agent 状态图编排
- Milvus Lite：本地向量数据库
- OpenAI：聊天模型和 Embedding
- pytest：确定性测试

## 安装

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
```

在 `.env` 中填写：

```text
OPENAI_API_KEY=你的 API Key
```

## 运行测试

```bash
pytest -v
```

## 启动服务

```bash
uvicorn learning_agent.api.app:app --reload
```

## 索引知识库

```bash
curl -X POST http://127.0.0.1:8000/documents/index
```

## 流式聊天

```bash
curl -N -X POST http://127.0.0.1:8000/chat/stream \
  -H "Content-Type: application/json" \
  -d '{"message":"根据我的笔记解释 LangGraph，并给我 7 天学习计划"}'
```

## 学习路线

1. 先看 `config.py`，理解配置如何进入应用。
2. 再看 `knowledge/documents.py`，理解 Markdown 如何变成文本块。
3. 接着看 `tools/`，理解 Agent 可以调用哪些确定性能力。
4. 然后看 `agent/graph.py`，理解 LangGraph 如何组织流程。
5. 最后看 `api/app.py`，理解 Agent 如何作为服务暴露出去。
```

- [ ] **Step 4: Run full tests**

Run: `pytest -v`

Expected: PASS for deterministic tests.

- [ ] **Step 5: Commit**

```bash
git add README.md knowledge_base/README.md src/learning_agent/api/app.py
git commit -m "docs: add learning agent usage guide"
```

## Task 11: Manual Runtime Verification

**Files:**
- No new files expected.
- Runtime commands only.

- [ ] **Step 1: Install dependencies**

Run:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

Expected: dependencies install successfully.

- [ ] **Step 2: Run deterministic test suite**

Run:

```bash
pytest -v
```

Expected: all tests pass.

- [ ] **Step 3: Start API server**

Run:

```bash
uvicorn learning_agent.api.app:app --reload
```

Expected: Uvicorn starts on `http://127.0.0.1:8000`.

- [ ] **Step 4: Check health endpoint**

Run:

```bash
curl http://127.0.0.1:8000/health
```

Expected when `.env` has no API key:

```json
{"status":"ok","has_openai_api_key":false}
```

Expected when `.env` has an API key:

```json
{"status":"ok","has_openai_api_key":true}
```

- [ ] **Step 5: Index notes**

Run:

```bash
curl -X POST http://127.0.0.1:8000/documents/index
```

Expected: response includes at least `files_indexed: 1` and `chunks_indexed: 1` after `knowledge_base/README.md` exists.

- [ ] **Step 6: Chat with SSE**

Run:

```bash
curl -N -X POST http://127.0.0.1:8000/chat/stream \
  -H "Content-Type: application/json" \
  -d '{"message":"根据我的笔记解释 LangGraph"}'
```

Expected with API key: SSE events include `event: delta` and final `event: metadata`.

Expected without API key: SSE includes `event: error` with `chat model is not configured`.

## Self-Review

- Spec coverage: The plan covers FastAPI, SSE, LangChain/LangGraph, RAG, Milvus Lite runtime wiring, Tool Calling, Prompt Engineering, deterministic tests, sample knowledge base, and README learning guidance.
- Scope check: Multi-Agent, MCP, Web UI, authentication, monitoring, and Docker Milvus are intentionally not implemented in version 1.
- Placeholder scan: No unfinished placeholder markers or open-ended "add tests" steps remain.
- Type consistency: `ChatRequest`, `IndexResult`, `RetrievedChunk`, `VectorStore`, `AgentState`, and tool names are used consistently across tasks.
