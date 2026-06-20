import asyncio

import pytest
from langchain_core.embeddings import Embeddings

from learning_agent.config import Settings
from learning_agent.knowledge.embeddings import LocalBgeEmbeddings, build_embeddings


class Encoded:
    def __init__(self, values):
        self.values = values

    def tolist(self):
        return self.values


class FakeSentenceTransformer:
    instances = []

    def __init__(self, model_name, device):
        self.model_name = model_name
        self.device = device
        self.calls = []
        self.__class__.instances.append(self)

    def encode(self, texts, normalize_embeddings):
        self.calls.append(
            {
                "texts": texts,
                "normalize_embeddings": normalize_embeddings,
            }
        )
        if isinstance(texts, str):
            return Encoded([0.1, 0.2])
        return Encoded([[0.1, 0.2] for _ in texts])


def test_build_embeddings_configures_local_bge_query_embedding():
    settings = Settings(
        _env_file=None,
        embedding_provider="local",
        embedding_model="BAAI/bge-small-zh-v1.5",
    )

    embeddings = build_embeddings(settings, model_class=FakeSentenceTransformer)
    vector = embeddings.embed_query("LangGraph")

    model = FakeSentenceTransformer.instances[-1]
    assert model.model_name == "BAAI/bge-small-zh-v1.5"
    assert model.device == "cpu"
    assert model.calls[0]["texts"].startswith("为这个句子生成表示以用于检索相关文章：")
    assert model.calls[0]["texts"].endswith("LangGraph")
    assert model.calls[0]["normalize_embeddings"] is True
    assert vector == [0.1, 0.2]


def test_embed_documents_normalizes_multiple_texts():
    settings = Settings(_env_file=None, embedding_provider="local")

    embeddings = build_embeddings(settings, model_class=FakeSentenceTransformer)
    vectors = embeddings.embed_documents(["LangGraph", "Milvus"])

    model = FakeSentenceTransformer.instances[-1]
    assert model.calls == [
        {
            "texts": ["LangGraph", "Milvus"],
            "normalize_embeddings": True,
        }
    ]
    assert vectors == [[0.1, 0.2], [0.1, 0.2]]


def test_embed_documents_skips_model_for_empty_list():
    settings = Settings(_env_file=None, embedding_provider="local")

    embeddings = build_embeddings(settings, model_class=FakeSentenceTransformer)
    vectors = embeddings.embed_documents([])

    model = FakeSentenceTransformer.instances[-1]
    assert vectors == []
    assert model.calls == []


def test_local_bge_embeddings_implements_langchain_sync_and_async_interface():
    settings = Settings(_env_file=None, embedding_provider="local")
    embeddings = build_embeddings(settings, model_class=FakeSentenceTransformer)

    assert isinstance(embeddings, Embeddings)
    assert isinstance(embeddings, LocalBgeEmbeddings)

    sync_documents = embeddings.embed_documents(["LangGraph", "Milvus"])
    async_documents = asyncio.run(embeddings.aembed_documents(["LangGraph", "Milvus"]))
    sync_query = embeddings.embed_query("LangGraph")
    async_query = asyncio.run(embeddings.aembed_query("LangGraph"))

    assert async_documents == sync_documents
    assert async_query == sync_query


def test_build_embeddings_rejects_unsupported_provider():
    settings = Settings(_env_file=None, embedding_provider="remote")

    with pytest.raises(ValueError, match="Unsupported embedding provider: remote"):
        build_embeddings(settings, model_class=FakeSentenceTransformer)
