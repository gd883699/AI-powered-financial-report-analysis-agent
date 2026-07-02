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
    assert "Acquire::Retries=5" in content
    assert "PIP_DEFAULT_TIMEOUT=120" in content
    assert "https://download.pytorch.org/whl/cpu" in content
    assert "pip install --no-cache-dir --index-url" in content
    assert "torch" in content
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
        "path: .env",
        "required: false",
        ".env",
        "8000:8000",
        "./.data:/app/.data",
        "./knowledge_base:/app/knowledge_base",
        "learning_agent_hf_cache:/cache/huggingface",
        "HF_HOME=/cache/huggingface",
        "DATA_DIR=/app/.data",
        "KNOWLEDGE_BASE_DIR=/app/knowledge_base",
        "SESSION_MEMORY_MODE=${SESSION_MEMORY_MODE:-memory}",
        "REDIS_URL=${REDIS_URL:-redis://redis:6379/0}",
        "healthcheck:",
        "redis:",
        "redis:7-alpine",
        "6379",
    ]

    for fragment in required_fragments:
        assert fragment in content


def test_docker_env_example_keeps_key_empty():
    content = read(".env.docker.example")
    lines = content.splitlines()
    api_key_lines = [line for line in lines if line.startswith("DEEPSEEK_API_KEY=")]

    assert api_key_lines == ["DEEPSEEK_API_KEY="]
    assert "DEEPSEEK_API_KEY=sk-" not in content
    assert "CHAT_MODEL=deepseek-v4-flash" in content
    assert "EMBEDDING_MODEL=BAAI/bge-small-zh-v1.5" in content
    assert "SESSION_MEMORY_MODE=memory" in content
    assert "REDIS_URL=redis://redis:6379/0" in content
