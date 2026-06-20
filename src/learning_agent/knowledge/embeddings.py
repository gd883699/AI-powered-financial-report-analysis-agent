from langchain_core.embeddings import Embeddings

from learning_agent.config import Settings


QUERY_INSTRUCTION = "为这个句子生成表示以用于检索相关文章："


class LocalBgeEmbeddings(Embeddings):
    def __init__(self, model):
        self.model = model

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        return self.model.encode(texts, normalize_embeddings=True).tolist()

    def embed_query(self, text: str) -> list[float]:
        return self.model.encode(
            f"{QUERY_INSTRUCTION}{text}",
            normalize_embeddings=True,
        ).tolist()


def build_embeddings(settings: Settings, model_class=None) -> LocalBgeEmbeddings:
    if settings.embedding_provider != "local":
        raise ValueError(f"Unsupported embedding provider: {settings.embedding_provider}")

    if model_class is None:
        from sentence_transformers import SentenceTransformer

        model_class = SentenceTransformer

    model = model_class(settings.embedding_model, device="cpu")
    return LocalBgeEmbeddings(model)
