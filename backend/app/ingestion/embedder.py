"""Embedding 客户端：底层用 LlamaIndex OpenAIEmbedding（DashScope 兼容协议）。

对外仍暴露 LangChain Embeddings 接口（embed_* / aembed_*），以便：
- vector_retriever / semantic_cache / pipeline 继续用 aembed_*
- RAGAS 继续接收 langchain Embeddings
"""

from __future__ import annotations

from langchain_core.embeddings import Embeddings
from llama_index.embeddings.openai import OpenAIEmbedding

from app.core.config import settings
from app.core.exceptions import ConfigurationError

_embeddings: Embeddings | None = None


class LlamaIndexEmbeddings(Embeddings):
    """LlamaIndex OpenAIEmbedding 的 LangChain Embeddings 适配器。"""

    def __init__(self) -> None:
        if not settings.embedding_api_key:
            raise ConfigurationError(
                "Embedding API key 未配置,请在.env 设置 EMBEDDING_API_KEY"
            )
        self._li = OpenAIEmbedding(
            model=settings.embedding_model,
            api_key=settings.embedding_api_key,
            api_base=settings.embedding_base_url,
            dimensions=settings.embedding_dim,
            embed_batch_size=settings.embedding_batch_size,
        )

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        return self._li.get_text_embedding_batch(texts)

    def embed_query(self, text: str) -> list[float]:
        return self._li.get_text_embedding(text)

    async def aembed_documents(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        return await self._li.aget_text_embedding_batch(texts)

    async def aembed_query(self, text: str) -> list[float]:
        return await self._li.aget_text_embedding(text)


def get_embeddings() -> Embeddings:
    global _embeddings
    if _embeddings is not None:
        return _embeddings
    _embeddings = LlamaIndexEmbeddings()
    return _embeddings
