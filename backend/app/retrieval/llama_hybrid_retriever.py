"""LlamaIndex BaseRetriever 包装：叶子检索走框架接口，实际召回仍委托 HybridRetriever。

LangGraph 继续编排 plan⇄retrieve 循环；本类只做数据面适配，权限过滤与 RRF
仍由自研 HybridRetriever（pgvector + zhparser）完成。
"""

from __future__ import annotations

from uuid import UUID

from llama_index.core.base.base_retriever import BaseRetriever
from llama_index.core.schema import NodeWithScore, QueryBundle, TextNode
from langsmith import traceable

from app.retrieval.hybrid_retriever import HybridRetriever
from app.retrieval.vector_retriever import RetrievedChunk


def chunk_to_node(chunk: RetrievedChunk) -> NodeWithScore:
    """RetrievedChunk → LlamaIndex NodeWithScore（元数据可逆）。"""
    node = TextNode(
        text=chunk.content,
        id_=str(chunk.chunk_id),
        metadata={
            "chunk_id": str(chunk.chunk_id),
            "document_id": str(chunk.document_id),
            "document_name": chunk.document_name,
            "page_no": chunk.page_no,
            "section_path": chunk.section_path,
            "sources": list(chunk.sources),
            "vector_rank": chunk.vector_rank,
            "vector_score": chunk.vector_score,
            "keyword_rank": chunk.keyword_rank,
            "keyword_score": chunk.keyword_score,
            "rrf_score": chunk.rrf_score,
            "rerank_score": chunk.rerank_score,
        },
    )
    return NodeWithScore(node=node, score=float(chunk.score))


def node_to_chunk(hit: NodeWithScore) -> RetrievedChunk:
    """NodeWithScore → RetrievedChunk，供 LangGraph state / citations 继续使用。"""
    meta = hit.node.metadata or {}
    sources_raw = meta.get("sources") or []
    sources = tuple(str(s) for s in sources_raw) if sources_raw else ()
    score = float(hit.score if hit.score is not None else meta.get("rrf_score") or 0.0)
    return RetrievedChunk(
        chunk_id=UUID(str(meta["chunk_id"])),
        document_id=UUID(str(meta["document_id"])),
        document_name=str(meta.get("document_name") or ""),
        content=hit.node.get_content(),
        page_no=meta.get("page_no"),
        section_path=meta.get("section_path"),
        score=score,
        sources=sources,
        vector_rank=meta.get("vector_rank"),
        vector_score=meta.get("vector_score"),
        keyword_rank=meta.get("keyword_rank"),
        keyword_score=meta.get("keyword_score"),
        rrf_score=meta.get("rrf_score"),
        rerank_score=meta.get("rerank_score"),
    )


class LlamaHybridRetriever(BaseRetriever):
    """LlamaIndex 检索器外观：内部委托 HybridRetriever.search。"""

    def __init__(
        self,
        *,
        recall_top_k: int,
        final_top_k: int,
        permission_tags: list[str] | None = None,
    ) -> None:
        super().__init__()
        self._hybrid = HybridRetriever()
        self.recall_top_k = recall_top_k
        self.final_top_k = final_top_k
        self.permission_tags = permission_tags

    def _retrieve(self, query_bundle: QueryBundle) -> list[NodeWithScore]:
        raise NotImplementedError("LlamaHybridRetriever 仅支持异步 aretrieve")

    @traceable(name="LlamaHybridRetriever.aretrieve", run_type="retriever")
    async def _aretrieve(self, query_bundle: QueryBundle) -> list[NodeWithScore]:
        chunks = await self._hybrid.search(
            query_bundle.query_str,
            recall_top_k=self.recall_top_k,
            final_top_k=self.final_top_k,
            permission_tags=self.permission_tags,
        )
        return [chunk_to_node(c) for c in chunks]

    async def search_chunks(self, query: str) -> list[RetrievedChunk]:
        """LangGraph 节点友好入口：返回现有 RetrievedChunk 列表。"""
        nodes = await self.aretrieve(query)
        return [node_to_chunk(n) for n in nodes]
