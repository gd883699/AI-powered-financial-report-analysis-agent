from learning_agent.knowledge.retriever import RetrievedChunk, VectorStore


def search_learning_notes(
    query: str,
    vector_store: VectorStore,
    limit: int = 4,
    report_id: str | None = None,
) -> list[RetrievedChunk]:
    if report_id is None:
        return vector_store.search(query, limit=limit)
    return vector_store.search(query, limit=limit, report_id=report_id)
