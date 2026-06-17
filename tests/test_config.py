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
