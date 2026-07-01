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


def test_index_markdown_directory_replaces_existing_report_chunks(tmp_path: Path):
    kb = tmp_path / "knowledge_base"
    kb.mkdir()
    (kb / "annual.md").write_text("# Annual Report\n\nRevenue increased.", encoding="utf-8")
    store = InMemoryVectorStore()

    index_markdown_directory(kb, store, "BAAI/bge-small-zh-v1.5", report_id="rpt-2025", company="ACME", year=2025)
    index_markdown_directory(kb, store, "BAAI/bge-small-zh-v1.5", report_id="rpt-2025", company="ACME", year=2025)

    results = store.search("Revenue", limit=10, report_id="rpt-2025")
    assert len(results) == 1
    assert results[0].report_id == "rpt-2025"
    assert results[0].company == "ACME"
    assert results[0].year == 2025


def test_index_markdown_directory_keeps_reports_isolated(tmp_path: Path):
    first = tmp_path / "first"
    second = tmp_path / "second"
    first.mkdir()
    second.mkdir()
    (first / "annual.md").write_text("# Annual Report\n\nRevenue increased.", encoding="utf-8")
    (second / "annual.md").write_text("# Annual Report\n\nRevenue declined.", encoding="utf-8")
    store = InMemoryVectorStore()

    index_markdown_directory(first, store, "BAAI/bge-small-zh-v1.5", report_id="rpt-2024", company="ACME", year=2024)
    index_markdown_directory(second, store, "BAAI/bge-small-zh-v1.5", report_id="rpt-2025", company="ACME", year=2025)

    results = store.search("Revenue", limit=10, report_id="rpt-2025")
    assert len(results) == 1
    assert results[0].report_id == "rpt-2025"
    assert "declined" in results[0].text
