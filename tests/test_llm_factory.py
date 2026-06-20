from pathlib import Path

from learning_agent.config import Settings
from learning_agent.llm.factory import build_chat_model, build_milvus_uri


def test_build_chat_model_uses_deepseek_settings():
    settings = Settings(
        _env_file=None,
        deepseek_api_key="test-key",
        deepseek_base_url="https://api.deepseek.com",
        chat_model="deepseek-v4-flash",
    )

    model = build_chat_model(settings)

    assert model.model_name == "deepseek-v4-flash"
    assert model.openai_api_base.rstrip("/") == "https://api.deepseek.com"
    assert model.streaming is True


def test_build_milvus_uri_uses_settings_db_path(tmp_path: Path):
    settings = Settings(_env_file=None, data_dir=tmp_path / "data")

    assert build_milvus_uri(settings) == str(tmp_path / "data" / "milvus_lite.db")
