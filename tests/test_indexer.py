from pathlib import Path

from learning_agent.knowledge.indexer import index_markdown_directory
from learning_agent.knowledge.retriever import InMemoryVectorStore


def test_index_markdown_directory_writes_chunks(tmp_path: Path):
    kb = tmp_path / "knowledge_base"
    kb.mkdir()
    (kb / "agent.md").write_text("# Agent\n\nLangGraph 编排 Agent。", encoding="utf-8")
    store = InMemoryVectorStore()

    result = index_markdown_directory(kb, store, "BAAI/bge-small-zh-v1.5")

    assert result.files_indexed == 1
    assert result.chunks_indexed == 1
    assert result.embedding_model == "BAAI/bge-small-zh-v1.5"
    assert store.search("LangGraph", limit=1)
