from pydantic import BaseModel, Field, field_validator

from learning_agent.reports.finance import Metric, Risk


class ChatRequest(BaseModel):
    message: str = Field(min_length=1)
    session_id: str | None = None
    report_id: str | None = None

    @field_validator("message")
    @classmethod
    def message_must_not_be_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("message must not be blank")
        return value


class HealthResponse(BaseModel):
    status: str
    chat_model_ready: bool
    embedding_model_ready: bool
    vector_store_ready: bool
    chat_model: str


class SourceReference(BaseModel):
    path: str
    title: str | None = None
    chunk_id: str
    excerpt: str


class IndexResult(BaseModel):
    files_indexed: int
    chunks_indexed: int
    embedding_model: str
    message: str


class AgentResponseMetadata(BaseModel):
    sources: list[SourceReference] = Field(default_factory=list)
    tools_used: list[str] = Field(default_factory=list)
    model: str


class ReportAnalysisResult(BaseModel):
    report_id: str
    metrics: list[Metric] = Field(default_factory=list)
    risks: list[Risk] = Field(default_factory=list)


class ReportMetadataResponse(BaseModel):
    title: str | None = None
    company_name: str | None = None
    year: int | None = None
    source_path: str
    page_count: int


class ReportChunkResponse(BaseModel):
    text: str
    source_path: str
    chunk_id: str
    page_number: int


class ReportAnalysisResponse(BaseModel):
    report_id: str
    metadata: ReportMetadataResponse
    chunks: list[ReportChunkResponse]
    metrics: list[Metric]
    risks: list[Risk]
