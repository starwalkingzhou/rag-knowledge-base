"""文档切分：LlamaIndex SentenceSplitter + 中文友好分隔。"""

from __future__ import annotations

import hashlib

from llama_index.core.node_parser import SentenceSplitter
from llama_index.core.schema import Document as LIDocument

from app.core.config import settings
from app.ingestion.types import IngestChunk


def _build_splitter() -> SentenceSplitter:
    return SentenceSplitter(
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
        paragraph_separator="\n\n",
        # 中文场景补充句读；与旧 RecursiveCharacterTextSplitter 意图对齐
        secondary_chunking_regex="[。！？；]",
    )


def split(documents: list[IngestChunk]) -> list[IngestChunk]:
    """切分并补齐 chunk 级 metadata。"""
    li_docs = [
        LIDocument(text=doc.page_content, metadata=dict(doc.metadata))
        for doc in documents
    ]
    nodes = _build_splitter().get_nodes_from_documents(li_docs)

    chunks: list[IngestChunk] = []
    for index, node in enumerate(nodes):
        text = node.get_content()
        metadata = dict(node.metadata or {})
        metadata["chunk_index"] = index
        metadata["chunk_hash"] = hashlib.md5(text.encode("utf-8")).hexdigest()
        chunks.append(IngestChunk(page_content=text, metadata=metadata))
    return chunks
