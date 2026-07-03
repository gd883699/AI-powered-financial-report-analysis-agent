import pytest
from pydantic import ValidationError

from learning_agent.api.schemas import (
    AgentResponseMetadata,
    ChatRequest,
    HealthResponse,
    IndexResult,
    SourceReference,
)


def test_chat_request_rejects_blank_message():
    with pytest.raises(ValidationError):
        ChatRequest(message="   ")


def test_chat_request_accepts_optional_report_scope():
    request = ChatRequest(message="收入是多少？", report_id="rpt-2025")

    assert request.message == "收入是多少？"
    assert request.report_id == "rpt-2025"
    assert request.session_id is None


def test_index_result_shape():
    result = IndexResult(
        files_indexed=2,
        chunks_indexed=7,
        embedding_model="BAAI/bge-small-zh-v1.5",
        message="Indexed 2 files",
    )

    assert result.files_indexed == 2
    assert result.chunks_indexed == 7
    assert result.embedding_model == "BAAI/bge-small-zh-v1.5"
    assert result.message == "Indexed 2 files"


def test_source_reference_keeps_path_and_chunk_id():
    source = SourceReference(
        path="knowledge_base/python.md",
        title="Python",
        chunk_id="python.md:0",
        excerpt="Python 学习笔记",
    )

    assert source.path == "knowledge_base/python.md"
    assert source.chunk_id == "python.md:0"
    assert source.excerpt == "Python 学习笔记"


def test_health_response_reports_component_readiness():
    health = HealthResponse(
        status="ok",
        chat_model_ready=True,
        embedding_model_ready=True,
        vector_store_ready=True,
        chat_model="deepseek-v4-flash",
    )

    assert health.chat_model == "deepseek-v4-flash"
    assert health.vector_store_ready is True


def test_agent_response_metadata_reports_model():
    metadata = AgentResponseMetadata(model="deepseek-v4-flash")

    assert metadata.model == "deepseek-v4-flash"
