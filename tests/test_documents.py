from pathlib import Path

from learning_agent.knowledge.documents import DocumentChunk, discover_markdown_files, load_and_chunk_markdown


def test_discover_markdown_files_recursively(tmp_path: Path):
    (tmp_path / "python.md").write_text("# Python\n", encoding="utf-8")
    nested = tmp_path / "agents"
    nested.mkdir()
    (nested / "langgraph.md").write_text("# LangGraph\n", encoding="utf-8")
    (tmp_path / "ignore.txt").write_text("ignore", encoding="utf-8")

    files = discover_markdown_files(tmp_path)

    assert [path.name for path in files] == ["langgraph.md", "python.md"]


def test_load_and_chunk_markdown_preserves_metadata(tmp_path: Path):
    note = tmp_path / "python.md"
    note.write_text("# Python\n\n" + "Agent development basics. " * 80, encoding="utf-8")

    chunks = load_and_chunk_markdown(tmp_path, chunk_size=120, chunk_overlap=20)

    assert chunks
    assert all(isinstance(chunk, DocumentChunk) for chunk in chunks)
    assert chunks[0].source_path == "python.md"
    assert chunks[0].chunk_id == "python.md:0"
    assert "Python" in chunks[0].text
