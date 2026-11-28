# 已知问题档案

记录已核实、待修复的缺陷，供后续排期。  
核实日期：2026-11-28。状态均为 **open**，修复后请改状态并补 PR/commit。

建议修复顺序（按严重度）：**ISSUE-003 → ISSUE-002 → ISSUE-004 → ISSUE-001 → ISSUE-005**，其余小问题可顺带或单独清。

---

## 高严重度

### ISSUE-003：语义缓存无失效，存在权限/内容泄漏窗

| 字段 | 内容 |
|------|------|
| 严重度 | 高 |
| 状态 | open |
| 位置 | `backend/app/services/semantic_cache_service.py`；写入/命中：`backend/app/services/chat_service.py`；变更侧：`document_service.delete` / `update_permission_tags` / `reindex` |
| 现象 | 删文档、改权限标签、reindex 后，相似问题最长约 1 小时（默认 `semantic_cache_ttl_seconds=3600`）仍可能命中旧答案与旧 citations |
| 根因 | 缓存 key 仅为「问题向量 + 用户 `permission_scope` 哈希」，不含文档可见性/版本；变更路径无 invalidate；命中后跳过检索与权限 SQL，也不回查 citation 文档是否仍可见 |
| 影响 | **绕过鉴权主路径**：降权/删除后同权限画像用户仍可读到已无权或已不存在的内容；reindex 后返回过期事实 |
| 建议修法 | （1）命中后校验 citation 对应文档仍存在且对当前用户可见，失败则丢弃并删条目；（2）删文档 / 改标签 / reindex 成功后按 `document_id` 失效或 flush 语义缓存；（3）TTL 仅作兜底，不能单独当修复 |
| 备注 | 现有 scope 隔离只防「不同权限组串缓存」，不防「同组内知识变更后仍读旧答案」。详见对话结论，属授权旁路而非单纯缓存不准 |

---

### ISSUE-002：Celery/Redis broker 失败时文档永久卡住

| 字段 | 内容 |
|------|------|
| 严重度 | 高 |
| 状态 | open |
| 位置 | `backend/app/services/document_service.py`：`upload` / `retry` / `reindex` |
| 现象 | 先 `commit` 再 `.delay()`，无 try/except。broker 不可用时接口 500，文档停在 `uploading` / `parsing` |
| 根因 | 入库任务投递与文档状态未做成可恢复事务；`retry` 仅接受 `status == failed`，卡住态无法自救 |
| 影响 | 用户无法通过产品重试恢复，需运维改库或手工补投递 |
| 建议修法 | `delay()` 包 try/except：失败则将文档标 `failed`（写清 error_message）并 commit，或提供「卡死态也可 retry/requeue」；可选 outbox / 定时扫描未投递任务 |

---

### ISSUE-004：MCP 上传默认公开且写接口无限流

| 字段 | 内容 |
|------|------|
| 严重度 | 高 |
| 状态 | open |
| 位置 | `backend/app/mcp_server/tools.py`（`upload_document`，约 `permission_tags` 默认 `None`） |
| 现象 | 不传标签时归一化为 `[]`，语义为任意登录用户可见；MCP 写路径未挂 `RateLimited` |
| 根因 | 默认值与「外部 Agent 很少主动传标签」叠加；鉴权有 admin 校验但缺默认收紧与限流 |
| 影响 | 敏感文档易被默认同步成公开；MCP 可被刷上传 |
| 建议修法 | 要求显式 `permission_tags`（或默认非公开策略）；MCP 写工具复用与 REST 同级的限流 |

---

## 中严重度

### ISSUE-001：滑动窗口限流把被拒请求也写入窗口

| 字段 | 内容 |
|------|------|
| 严重度 | 中 |
| 状态 | open |
| 位置 | `backend/app/core/rate_limiter.py` |
| 现象 | 超限后重试越频繁，窗口内成员越多，恢复越晚 |
| 根因 | pipeline 内虽先 `zcard` 再 `zadd`，但 **判定在 `execute` 之后**，被拒请求已 `zadd` 进集合 |
| 影响 | 高峰误伤正常用户，限流从「保护」变成「越锁越死」 |
| 建议修法 | 先判定未超限再写入（可用 Lua / 两段事务：count → 通过才 zadd）；被拒请求不得占用配额 |

---

### ISSUE-005：文档列表 N+1 查询 latest_task

| 字段 | 内容 |
|------|------|
| 严重度 | 中 |
| 状态 | open |
| 位置 | `backend/app/api/routes/documents.py`：`list_documents` → `_to_document_read` → `get_latest_task` |
| 现象 | 每条文档单独查一次最新任务；`page_size=100` 约 101 条 SQL |
| 根因 | 列表组装未批量预取 latest ingestion task |
| 影响 | 列表与进度轮询变慢，DB 负载升高 |
| 建议修法 | repository 批量查「每文档最新 task」并 map 回填，或列表专用 join/子查询 |

---

## 低严重度

### ISSUE-006：DOCX MIME 常量含空格

| 字段 | 内容 |
|------|------|
| 严重度 | 低 |
| 状态 | open |
| 位置 | `backend/app/services/document_service.py`（`_ACCEPTED_MIME_TYPES` / `_ACCEPTED_SUFFIXES`）；`backend/app/api/routes/documents.py`（`_DOCX_MIME`） |
| 现象 | 形如 `wordprocessingml. document`（多空格），错误 MIME 会入库并用于下载 `Content-Type` |
| 建议修法 | 改为标准 `application/vnd.openxmlformats-officedocument.wordprocessingml.document`；评估是否需数据迁移修正历史行 |

---

### ISSUE-007：下载头 `filename*=` 写法错误

| 字段 | 内容 |
|------|------|
| 严重度 | 低 |
| 状态 | open |
| 位置 | `backend/app/api/routes/documents.py`（`download_document` 的 `Content-Disposition`） |
| 现象 | 写成 `filename *= UTF-8''...`（`filename` 与 `*=` 之间有空格），部分浏览器忽略 RFC 5987 编码文件名 |
| 建议修法 | 改为 `filename*=UTF-8''...`（可同时保留 ASCII `filename="..."` 回退） |

---

### ISSUE-008：同 hash 二次上传丢弃新权限且失败态不重入

| 字段 | 内容 |
|------|------|
| 严重度 | 低 |
| 状态 | open |
| 位置 | `backend/app/services/document_service.py`：`upload` 中 `get_by_hash` 命中后直接 `return existing` |
| 现象 | 幂等复用时不更新本次传入的 `permission_tags`；若已有记录为 `failed`，也不会重新触发入库 |
| 建议修法 | 明确产品语义：复用时是否合并/覆盖标签；`failed` 命中可走 retry 或返回明确提示 |

---

### ISSUE-009：MCP 知识库统计口径不一致

| 字段 | 内容 |
|------|------|
| 严重度 | 低 |
| 状态 | open |
| 位置 | `DocumentService.get_stats`；`document_repo.count` vs `chunk_repo.count_visible` |
| 现象 | `document_count` 含各状态可见文档；`chunk_count` / `last_indexed_at` 仅 `ready`；REST 无对等 KB stats 接口，前后口径难对齐 |
| 建议修法 | 统一「可检索规模」语义（例如 document_count 也只计 ready），并在 MCP/REST 文档中写清定义 |

---

## 修订记录

| 日期 | 说明 |
|------|------|
| 2026-11-28 | 初版：对照代码核实后建档（限流、broker 卡住、语义缓存、MCP 公开、N+1 及若干小问题） |
