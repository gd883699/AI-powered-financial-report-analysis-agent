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
