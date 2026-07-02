from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Financial Report Analysis Agent"
    llm_provider: str = Field(default="deepseek", validation_alias="LLM_PROVIDER")
    deepseek_api_key: str = Field(default="", validation_alias="DEEPSEEK_API_KEY")
    deepseek_base_url: str = Field(default="https://api.deepseek.com", validation_alias="DEEPSEEK_BASE_URL")
    chat_model: str = Field(default="deepseek-v4-flash", validation_alias="CHAT_MODEL")
    embedding_provider: str = Field(default="local", validation_alias="EMBEDDING_PROVIDER")
    embedding_model: str = Field(default="BAAI/bge-small-zh-v1.5", validation_alias="EMBEDDING_MODEL")
    frontend_origin: str = Field(default="http://localhost:5173", validation_alias="FRONTEND_ORIGIN")
    knowledge_base_dir: Path = Field(default=Path("knowledge_base"), validation_alias="KNOWLEDGE_BASE_DIR")
    data_dir: Path = Field(default=Path(".data"), validation_alias="DATA_DIR")
    milvus_collection: str = Field(default="learning_notes_bge_v1", validation_alias="MILVUS_COLLECTION")
    session_memory_mode: str = Field(default="memory", validation_alias="SESSION_MEMORY_MODE")
    redis_url: str = Field(default="redis://localhost:6379/0", validation_alias="REDIS_URL")
    session_memory_key_prefix: str = Field(default="agent", validation_alias="SESSION_MEMORY_KEY_PREFIX")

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


@lru_cache
def get_settings() -> Settings:
    return Settings()
