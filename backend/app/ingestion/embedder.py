"""Embedding 客户端：LlamaIndex 官方 DashScopeEmbedding。

不再使用带 OpenAI 模型白名单的 OpenAIEmbedding。
对外仍暴露 LangChain Embeddings 接口（embed_* / aembed_*），以便：
- vector_retriever / semantic_cache / pipeline 继续用 aembed_*
- RAGAS 继续接收 langchain Embeddings

query 走 text_type=query，document 走 text_type=document（DashScope 非对称检索约定）。
"""

from __future__ import annotations

from langchain_core.embeddings import Embeddings
from llama_index.embeddings.dashscope import (
    DashScopeEmbedding,
    DashScopeTextEmbeddingType,
)

from app.core.config import settings
from app.core.exceptions import ConfigurationError

_embeddings: Embeddings | None = None


def _require_vectors(vectors: list[list[float] | None], *, n: int) -> list[list[float]]:
    if len(vectors) != n or any(v is None or len(v) == 0 for v in vectors):
        raise ConfigurationError("DashScope embedding 返回空结果，请检查 API Key 与模型名")
    return [list(v) for v in vectors]  # type: ignore[arg-type]


class LlamaIndexEmbeddings(Embeddings):
    """DashScopeEmbedding 的 LangChain Embeddings 适配器。"""

    def __init__(self) -> None:
        if not settings.embedding_api_key:
            raise ConfigurationError(
                "Embedding API key 未配置,请在.env 设置 EMBEDDING_API_KEY"
            )
        # document 路径默认；query 由 _get_query_embedding 固定 text_type=query
        self._li = DashScopeEmbedding(
            model_name=settings.embedding_model,
            api_key=settings.embedding_api_key,
            text_type=DashScopeTextEmbeddingType.TEXT_TYPE_DOCUMENT,
            embed_batch_size=min(settings.embedding_batch_size, 25),
        )

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        return _require_vectors(self._li.get_text_embedding_batch(texts), n=len(texts))

    def embed_query(self, text: str) -> list[float]:
        vec = self._li.get_query_embedding(text)
        if not vec:
            raise ConfigurationError("DashScope query embedding 返回空结果")
        return list(vec)

    async def aembed_documents(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        vectors = await self._li.aget_text_embedding_batch(texts)
        return _require_vectors(vectors, n=len(texts))

    async def aembed_query(self, text: str) -> list[float]:
        vec = await self._li.aget_query_embedding(text)
        if not vec:
            raise ConfigurationError("DashScope query embedding 返回空结果")
        return list(vec)


def get_embeddings() -> Embeddings:
    global _embeddings
    if _embeddings is not None:
        return _embeddings
    _embeddings = LlamaIndexEmbeddings()
    return _embeddings
