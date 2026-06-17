import pytest
from pydantic import ValidationError

from learning_agent.api.schemas import ChatRequest, IndexResult, SourceReference


def test_chat_request_rejects_blank_message():
    with pytest.raises(ValidationError):
        ChatRequest(message="   ")


def test_index_result_shape():
    result = IndexResult(files_indexed=2, chunks_indexed=7, message="Indexed 2 files")

    assert result.files_indexed == 2
    assert result.chunks_indexed == 7
    assert result.message == "Indexed 2 files"


def test_source_reference_keeps_path_and_chunk_id():
    source = SourceReference(path="knowledge_base/python.md", title="Python", chunk_id="python.md:0")

    assert source.path == "knowledge_base/python.md"
    assert source.chunk_id == "python.md:0"
