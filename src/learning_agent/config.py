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

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    @property
    def has_openai_api_key(self) -> bool:
        return bool(self.openai_api_key.strip())

    @property
    def milvus_db_path(self) -> Path:
        return self.data_dir / "milvus_lite.db"


@lru_cache
def get_settings() -> Settings:
    return Settings()
