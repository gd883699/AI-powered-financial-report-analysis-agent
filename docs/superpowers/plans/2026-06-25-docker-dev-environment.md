# Docker Development Environment Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a Docker Compose based development environment that runs the Learning Agent backend in an isolated container while keeping local source editing, persistent Milvus Lite data, and persistent Hugging Face model cache.

**Architecture:** Use one `api` service in `docker-compose.yml` for the current Python backend. Build dependencies into `Dockerfile.dev`, bind mount the repository for hot reload, read secrets from the ignored local `.env`, and persist `.data` plus Hugging Face cache outside the container lifecycle. Keep this as a development-only setup and leave production packaging for a later phase.

**Tech Stack:** Docker Compose, Python 3.11 slim, FastAPI, uvicorn reload, LangChain, LangGraph, sentence-transformers, Milvus Lite, pytest.

---

## File Structure

- Create `.dockerignore`: exclude local virtualenvs, Git internals, data files, caches, worktrees, and future frontend dependency folders from image build context.
- Create `Dockerfile.dev`: install system dependencies, install the Python package with development extras, and run the API in reload mode.
- Create `docker-compose.yml`: define the `api` service, port mapping, env file, bind mounts, model cache volume, and health check.
- Create `.env.docker.example`: provide safe Docker-oriented defaults with an empty `DEEPSEEK_API_KEY`.
- Create `tests/test_docker_config.py`: static tests that verify Docker files include required safety and runtime settings.
- Create `docs/learning/docker-dev.zh.md`: Chinese guide for Docker startup, testing, indexing, chatting, troubleshooting, and cleanup.
- Modify `README.md`: add a short Docker development section and link to the full Chinese guide.

---

### Task 1: Static Docker Configuration Tests

**Files:**
- Create: `tests/test_docker_config.py`

- [ ] **Step 1: Write failing tests for required Docker files and safety rules**

Create `tests/test_docker_config.py`:

```python
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def test_dockerignore_excludes_local_state_and_secrets():
    content = read(".dockerignore")

    required_entries = {
        ".git",
        ".venv",
        ".data",
        ".env",
        ".worktrees",
        "__pycache__",
        "frontend/node_modules",
    }

    for entry in required_entries:
        assert entry in content


def test_dev_dockerfile_installs_project_and_uses_no_secret_env():
    content = read("Dockerfile.dev")

    assert "FROM python:3.11-slim" in content
    assert "pip install --no-cache-dir -e .[dev]" in content
    assert "uvicorn learning_agent.api.app:app" in content
    assert "DEEPSEEK_API_KEY=" not in content
    assert "OPENAI_API_KEY=" not in content


def test_compose_api_service_persists_data_and_model_cache():
    content = read("docker-compose.yml")

    required_fragments = [
        "api:",
        "build:",
        "dockerfile: Dockerfile.dev",
        "env_file:",
        ".env",
        "8000:8000",
        "./.data:/app/.data",
        "./knowledge_base:/app/knowledge_base",
        "learning_agent_hf_cache:/cache/huggingface",
        "HF_HOME=/cache/huggingface",
        "DATA_DIR=/app/.data",
        "KNOWLEDGE_BASE_DIR=/app/knowledge_base",
        "healthcheck:",
    ]

    for fragment in required_fragments:
        assert fragment in content


def test_docker_env_example_keeps_key_empty():
    content = read(".env.docker.example")

    assert "DEEPSEEK_API_KEY=" in content
    assert "DEEPSEEK_API_KEY=sk-" not in content
    assert "CHAT_MODEL=deepseek-v4-flash" in content
    assert "EMBEDDING_MODEL=BAAI/bge-small-zh-v1.5" in content
```

- [ ] **Step 2: Run tests to verify they fail because files do not exist**

Run:

```bash
.venv/bin/python -m pytest tests/test_docker_config.py -q
```

Expected: FAIL with `FileNotFoundError` for `.dockerignore`, `Dockerfile.dev`, `docker-compose.yml`, or `.env.docker.example`.

- [ ] **Step 3: Commit only the failing test if following strict TDD checkpoints**

```bash
git add tests/test_docker_config.py
git commit -m "test: specify docker dev environment"
```

---

### Task 2: Docker Build Context and Development Image

**Files:**
- Create: `.dockerignore`
- Create: `Dockerfile.dev`
- Test: `tests/test_docker_config.py`

- [ ] **Step 1: Create `.dockerignore`**

Add:

```text
.git
.agents
.codex
.worktrees
.venv
venv
__pycache__
*.pyc
.pytest_cache
.mypy_cache
.ruff_cache
.data
.env
.env.*
!.env.example
!.env.docker.example
frontend/node_modules
frontend/dist
node_modules
dist
build
.DS_Store
```

- [ ] **Step 2: Create `Dockerfile.dev`**

Add:

```dockerfile
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        build-essential \
        curl \
        git \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml README.md ./
COPY src ./src
COPY tests ./tests

RUN python -m pip install --upgrade pip \
    && pip install --no-cache-dir -e .[dev]

EXPOSE 8000

CMD ["uvicorn", "learning_agent.api.app:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]
```

- [ ] **Step 3: Run focused static tests**

Run:

```bash
.venv/bin/python -m pytest tests/test_docker_config.py::test_dockerignore_excludes_local_state_and_secrets tests/test_docker_config.py::test_dev_dockerfile_installs_project_and_uses_no_secret_env -q
```

Expected: PASS for these two tests.

- [ ] **Step 4: Commit Docker build files**

```bash
git add .dockerignore Dockerfile.dev tests/test_docker_config.py
git commit -m "build: add backend development Dockerfile"
```

---

### Task 3: Docker Compose Service and Safe Environment Example

**Files:**
- Create: `docker-compose.yml`
- Create: `.env.docker.example`
- Test: `tests/test_docker_config.py`

- [ ] **Step 1: Create `docker-compose.yml`**

Add:

```yaml
services:
  api:
    build:
      context: .
      dockerfile: Dockerfile.dev
    image: learning-agent-api:dev
    container_name: learning-agent-api-dev
    env_file:
      - .env
    environment:
      - DATA_DIR=/app/.data
      - KNOWLEDGE_BASE_DIR=/app/knowledge_base
      - HF_HOME=/cache/huggingface
      - TRANSFORMERS_CACHE=/cache/huggingface/transformers
    ports:
      - "8000:8000"
    volumes:
      - ./:/app
      - ./.data:/app/.data
      - ./knowledge_base:/app/knowledge_base
      - learning_agent_hf_cache:/cache/huggingface
    healthcheck:
      test: ["CMD", "curl", "-fsS", "http://localhost:8000/health"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 20s
    command:
      - uvicorn
      - learning_agent.api.app:app
      - --host
      - 0.0.0.0
      - --port
      - "8000"
      - --reload

volumes:
  learning_agent_hf_cache:
```

- [ ] **Step 2: Create `.env.docker.example`**

Add:

```text
LLM_PROVIDER=deepseek
DEEPSEEK_API_KEY=
DEEPSEEK_BASE_URL=https://api.deepseek.com
CHAT_MODEL=deepseek-v4-flash
EMBEDDING_PROVIDER=local
EMBEDDING_MODEL=BAAI/bge-small-zh-v1.5
FRONTEND_ORIGIN=http://localhost:5173
KNOWLEDGE_BASE_DIR=/app/knowledge_base
DATA_DIR=/app/.data
MILVUS_COLLECTION=learning_notes_bge_v1
```

- [ ] **Step 3: Run all Docker static tests**

Run:

```bash
.venv/bin/python -m pytest tests/test_docker_config.py -q
```

Expected: PASS.

- [ ] **Step 4: Validate Compose syntax**

Run:

```bash
docker compose config
```

Expected: Docker prints the normalized compose configuration and exits with code 0.

- [ ] **Step 5: Commit Compose files**

```bash
git add docker-compose.yml .env.docker.example tests/test_docker_config.py
git commit -m "build: add docker compose development service"
```

---

### Task 4: Docker Usage Documentation

**Files:**
- Create: `docs/learning/docker-dev.zh.md`
- Modify: `README.md`

- [ ] **Step 1: Create the Chinese Docker guide**

Create `docs/learning/docker-dev.zh.md`:

````markdown
# Docker 开发环境指南

## 目标

这套 Docker Compose 配置用于开发阶段。源码仍保存在本机，Python 运行环境、项目依赖和后端服务运行在容器中。

## 首次准备

复制环境变量示例：

```bash
cp .env.docker.example .env
```

编辑 `.env`，填入重新生成后的 DeepSeek API Key：

```text
DEEPSEEK_API_KEY=你的新 Key
```

不要把 `.env` 提交到 Git。

## 构建镜像

```bash
docker compose build api
```

## 启动后端

```bash
docker compose up api
```

访问：

```text
http://localhost:8000/health
```

## 在容器里运行测试

```bash
docker compose run --rm api pytest -q
```

## 索引知识库

```bash
curl -X POST http://localhost:8000/documents/index
```

首次索引会下载 BGE 模型，耗时取决于网络。模型缓存保存在 Docker volume `learning_agent_hf_cache`。

## 流式聊天

```bash
curl -N -X POST http://localhost:8000/chat/stream \
  -H "Content-Type: application/json" \
  -d '{"message":"根据我的笔记解释 LangGraph"}'
```

## 常用清理

停止容器：

```bash
docker compose down
```

删除容器和镜像：

```bash
docker compose down --rmi local
```

删除模型缓存 volume：

```bash
docker volume rm web-chat_learning_agent_hf_cache
```

实际 volume 名称可能带有当前目录前缀，可用下面命令查看：

```bash
docker volume ls | grep learning_agent_hf_cache
```

删除 Milvus Lite 数据：

```bash
rm -rf .data
```

执行删除命令前请确认不再需要本地索引数据。

## 本机 `.venv`

Docker 跑通前不要删除 `.venv`。确认后端构建、测试、启动和聊天都能在 Docker 中完成后，`.venv` 可以作为可选本地环境保留或手动删除。
````

- [ ] **Step 2: Update README with a concise Docker section**

Add after the installation section:

````markdown
## Docker 开发环境

如果希望隔离本机 Python 环境，可以使用开发版 Docker Compose：

```bash
cp .env.docker.example .env
docker compose build api
docker compose up api
```

然后访问：

```text
http://localhost:8000/health
```

完整说明见 [Docker 开发环境指南](docs/learning/docker-dev.zh.md)。
````

- [ ] **Step 3: Verify documentation has no real key**

Run:

```bash
rg -n "sk-[A-Za-z0-9_-]{12,}|DEEPSEEK_API_KEY=sk-" README.md docs/learning/docker-dev.zh.md .env.docker.example
```

Expected: no output.

- [ ] **Step 4: Commit documentation**

```bash
git add README.md docs/learning/docker-dev.zh.md
git commit -m "docs: explain docker development workflow"
```

---

### Task 5: Container Build and Runtime Verification

**Files:**
- Modify only if verification reveals a concrete issue:
  - `Dockerfile.dev`
  - `docker-compose.yml`
  - `docs/learning/docker-dev.zh.md`

- [ ] **Step 1: Run the full local Python test suite**

Run:

```bash
.venv/bin/python -m pytest -q
```

Expected: all tests pass.

- [ ] **Step 2: Build the Docker image**

Run:

```bash
docker compose build api
```

Expected: image builds successfully. If the command fails while downloading packages, record the network failure and do not change application code.

- [ ] **Step 3: Run tests inside Docker**

Run:

```bash
docker compose run --rm api pytest -q
```

Expected: all tests pass inside the container.

- [ ] **Step 4: Start the API service**

Run:

```bash
docker compose up api
```

Expected: FastAPI starts on `0.0.0.0:8000`.

- [ ] **Step 5: Check health from another terminal**

Run:

```bash
curl -fsS http://localhost:8000/health
```

Expected response contains:

```json
{
  "status": "ok",
  "chat_model": "deepseek-v4-flash"
}
```

- [ ] **Step 6: Stop the service**

Run:

```bash
docker compose down
```

Expected: the `api` container stops and the Hugging Face cache volume remains available for future runs.

- [ ] **Step 7: Commit verification fixes if any were needed**

If files changed during verification:

```bash
git add Dockerfile.dev docker-compose.yml docs/learning/docker-dev.zh.md
git commit -m "fix: stabilize docker development runtime"
```

If no files changed, do not create an empty commit.

---

## Execution Notes

- Do not commit `.env`.
- Do not commit `.data`.
- Do not delete `.venv` during implementation.
- Use network escalation for `docker compose build api` if package download is blocked.
- If Docker Desktop is not running, start it before build verification.
- Keep this Docker work separate from the remaining Web chat UI tasks.
