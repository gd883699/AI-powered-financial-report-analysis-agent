from pathlib import Path

from learning_agent.config import Settings


def test_settings_have_learning_agent_defaults():
    settings = Settings(_env_file=None)

    assert settings.app_name == "Personal Learning Knowledge Agent"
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
