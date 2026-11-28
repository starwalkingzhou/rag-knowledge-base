"""非流式答案合成：LlamaIndex ResponseSynthesizer + DashScope 兼容 LLM。

仅用于评测 / MCP 等非 SSE 路径；在线聊天仍走 ChatService + LangChain stream_generate，
以保留逐 token 推送与既有引用 prompt 契约。
"""

from __future__ import annotations

from functools import lru_cache

from llama_index.core.base.response.schema import Response
from llama_index.core.prompts import PromptTemplate
from llama_index.core.response_synthesizers import ResponseMode, get_response_synthesizer
from llama_index.core.schema import NodeWithScore, TextNode
from llama_index.llms.openai import OpenAI

from app.core.config import settings
from app.core.exceptions import ConfigurationError
from app.llm.prompts import format_context
from app.retrieval.vector_retriever import RetrievedChunk

# 与 prompts._SYSTEM_PROMPT 引用规则对齐；模板变量用 LlamaIndex 约定的 context_str / query_str
_TEXT_QA_TEMPLATE = PromptTemplate(
    """你是企业知识库助手,必须严格遵守以下规则:

1. 只基于下面【参考资料】中提供的【片段】作答,禁止使用片段之外的常识或主观推断。
2. 如果所有片段都无法回答用户问题,直接回复:“抱歉,知识库中没有找到相关信息。”不要编造。
3. 回答使用简体中文,使用 Markdown 排版(必要时使用列表、加粗等结构)。
4. 引用规则( ** 最重要 ** ,违反任何一条都视为错误):
    - 在每个结论后用方括号标注片段编号,例如[1]或[2][3]。
    - 编号 N 必须 ** 精确指向"下方编号为 N 的那个片段" ** ,并且该结论的内容能在N 号片段的原文中 ** 直接找到对应文字 ** 。
    -** 禁止 ** 因为某个片段与结论“同属一份文档“就标该片段编号;同一份文档的不同片段算不同片段。
    -** 禁止 ** 把多个编号合写成[1,2]或[1-3],多个并列写成[1][2]。
    -** 禁止 ** 在编号外加反引号或尖括号。
    - 找不到能直接支撑该结论的片段,就 ** 不要给那句话加引用 ** ,宁缺毋滥。
5. 不要重复粘贴参考资料原文,只引用其中关键信息。

【参考资料】
{context_str}

用户问题：{query_str}

请按规则作答："""
)


@lru_cache(maxsize=1)
def get_llama_chat_llm() -> OpenAI:
    if not settings.chat_api_key:
        raise ConfigurationError("Chat API key 未配置,请在 .env 设置 CHAT_API_KEY")
    return OpenAI(
        model=settings.chat_model,
        api_key=settings.chat_api_key,
        api_base=settings.chat_base_url,
        temperature=0.0,
    )


async def synthesize_answer(
    question: str, chunks: list[RetrievedChunk]
) -> str:
    """用 LlamaIndex Compact synthesizer 生成完整答案（非流式）。"""
    # 预先按本仓「片段 N」格式拼好上下文，保证 [N] 引用与 SSE 路径一致
    context = format_context(chunks)
    node = TextNode(text=context)
    synthesizer = get_response_synthesizer(
        llm=get_llama_chat_llm(),
        response_mode=ResponseMode.COMPACT,
        text_qa_template=_TEXT_QA_TEMPLATE,
        verbose=False,
    )
    response: Response = await synthesizer.asynthesize(
        query=question,
        nodes=[NodeWithScore(node=node, score=1.0)],
    )
    return str(response).strip()
