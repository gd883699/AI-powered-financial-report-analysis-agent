from learning_agent.knowledge.retriever import RetrievedChunk, VectorStore


def search_learning_notes(query: str, vector_store: VectorStore, limit: int = 4) -> list[RetrievedChunk]:
    return vector_store.search(query, limit=limit)
