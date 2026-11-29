"""文档切分：与 master 对齐的递归字符切分。

量尺 = 字符（length_function=len）；策略 = RecursiveCharacterTextSplitter + 中文分隔符。
输出仍为 IngestChunk，供 LlamaIndex 数据面（DashScope embedding）与 pipeline 使用。
"""

from __future__ import annotations

import hashlib
import re

from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.core.config import settings
from app.ingestion.types import IngestChunk

# 去掉空白与常见中英文标点后若为空，视为空壳 chunk（避免脏数据入库）
_CONTENTLESS_RE = re.compile(r"[\s\W_]+", re.UNICODE)


def _build_splitter() -> RecursiveCharacterTextSplitter:
    return RecursiveCharacterTextSplitter(
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
        # 中文场景下默认分隔符过于偏英文,这里加入中文标点;空串作为兜底
        separators=["\n\n", "\n", "。", "！", "？", "；", "，", " ", ""],
        length_function=len,
        is_separator_regex=False,
    )


def _is_contentless(text: str) -> bool:
    stripped = text.strip()
    if not stripped:
        return True
    return not _CONTENTLESS_RE.sub("", stripped)


def split(documents: list[IngestChunk]) -> list[IngestChunk]:
    """切分并补齐 chunk 级 metadata。"""
    splitter = _build_splitter()
    raw_chunks: list[IngestChunk] = []
    for doc in documents:
        pieces = splitter.split_text(doc.page_content)
        for piece in pieces:
            if _is_contentless(piece):
                continue
            metadata = dict(doc.metadata)
            raw_chunks.append(IngestChunk(page_content=piece, metadata=metadata))

    chunks: list[IngestChunk] = []
    for index, chunk in enumerate(raw_chunks):
        metadata = dict(chunk.metadata)
        metadata["chunk_index"] = index
        metadata["chunk_hash"] = hashlib.md5(
            chunk.page_content.encode("utf-8")
        ).hexdigest()
        chunks.append(IngestChunk(page_content=chunk.page_content, metadata=metadata))
    return chunks
