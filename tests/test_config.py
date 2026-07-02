from pathlib import Path

from learning_agent.config import Settings


def test_settings_have_financial_report_defaults(monkeypatch):
    for key in (
        "LLM_PROVIDER",
        "DEEPSEEK_API_KEY",
        "DEEPSEEK_BASE_URL",
        "CHAT_MODEL",
        "EMBEDDING_PROVIDER",
        "EMBEDDING_MODEL",
        "FRONTEND_ORIGIN",
        "KNOWLEDGE_BASE_DIR",
        "DATA_DIR",
        "MILVUS_COLLECTION",
        "SESSION_MEMORY_MODE",
        "REDIS_URL",
        "SESSION_MEMORY_KEY_PREFIX",
    ):
        monkeypatch.delenv(key, raising=False)

    settings = Settings(_env_file=None)

    assert settings.app_name == "Financial Report Analysis Agent"
    assert settings.llm_provider == "deepseek"
    assert settings.deepseek_api_key == ""
    assert settings.deepseek_base_url == "https://api.deepseek.com"
    assert settings.chat_model == "deepseek-v4-flash"
    assert settings.embedding_provider == "local"
    assert settings.embedding_model == "BAAI/bge-small-zh-v1.5"
    assert settings.frontend_origin == "http://localhost:5173"
    assert settings.knowledge_base_dir == Path("knowledge_base")
    assert settings.data_dir == Path(".data")
    assert settings.milvus_collection == "learning_notes_bge_v1"
    assert settings.milvus_db_path == Path(".data/milvus_lite.db")
    assert settings.session_memory_mode == "memory"
    assert settings.redis_url == "redis://localhost:6379/0"
    assert settings.session_memory_key_prefix == "agent"


def test_settings_detect_api_key_readiness(tmp_path: Path):
    ready = Settings(
        _env_file=None,
        deepseek_api_key="test-key",
        data_dir=tmp_path / "data",
    )
    missing = Settings(
        _env_file=None,
        deepseek_api_key="",
        data_dir=tmp_path / "data",
    )

    assert ready.has_chat_api_key is True
    assert missing.has_chat_api_key is False


def test_settings_read_provider_values_from_environment(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "environment-llm-provider")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "environment-key")
    monkeypatch.setenv("DEEPSEEK_BASE_URL", "https://deepseek.example.com")
    monkeypatch.setenv("CHAT_MODEL", "environment-chat-model")
    monkeypatch.setenv("EMBEDDING_PROVIDER", "environment-embedding-provider")
    monkeypatch.setenv("EMBEDDING_MODEL", "environment-embedding-model")
    monkeypatch.setenv("FRONTEND_ORIGIN", "https://frontend.example.com")
    monkeypatch.setenv("SESSION_MEMORY_MODE", "redis")
    monkeypatch.setenv("REDIS_URL", "redis://redis:6379/2")
    monkeypatch.setenv("SESSION_MEMORY_KEY_PREFIX", "test-agent")

    settings = Settings(_env_file=None)

    assert settings.llm_provider == "environment-llm-provider"
    assert settings.deepseek_api_key == "environment-key"
    assert settings.deepseek_base_url == "https://deepseek.example.com"
    assert settings.chat_model == "environment-chat-model"
    assert settings.embedding_provider == "environment-embedding-provider"
    assert settings.embedding_model == "environment-embedding-model"
    assert settings.frontend_origin == "https://frontend.example.com"
    assert settings.session_memory_mode == "redis"
    assert settings.redis_url == "redis://redis:6379/2"
    assert settings.session_memory_key_prefix == "test-agent"
