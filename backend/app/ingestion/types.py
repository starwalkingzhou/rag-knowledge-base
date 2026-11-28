"""摄入链路共用的轻量文档块类型。

切分/嵌入已迁到 LlamaIndex；pipeline / ORM 仍只需 page_content + metadata，
用本 dataclass 做边界，避免继续依赖 langchain_core.documents.Document。
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class IngestChunk:
    page_content: str
    metadata: dict = field(default_factory=dict)
