from pathlib import Path

from learning_agent.config import Settings
from learning_agent.llm.factory import build_milvus_uri


def test_build_milvus_uri_uses_settings_db_path(tmp_path: Path):
    settings = Settings(openai_api_key="test-key", data_dir=tmp_path / "data")

    assert build_milvus_uri(settings) == str(tmp_path / "data" / "milvus_lite.db")
