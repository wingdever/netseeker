# ADR-0001: 架构基线 — 模块边界与耦合约束（基于代码知识图谱）

- 日期：2026-07-24
- 来源：`codebase-memory-mcp` 对 netseeker 全量索引（`project = home-wing-Workspace-netseeker`，2690 节点 / 5385 边，`full` 模式）后执行 `get_architecture(aspects=['all'])` 的社区检测（Leiden）结果。

## Status

Accepted

## Context

NetSeeker 此前**没有任何书面架构记录**——模块边界只存在于开发者的脑中和文件夹划分里，接手项目的开发智能体（agent）或新成员只能靠逐文件阅读去"猜"结构。

为建立可信基线，我们用 `codebase-memory-mcp` 把整个代码库索引用成知识图谱，再用 `get_architecture` 做 Leiden 社区检测。结果显示：**事实上的模块边界与现有文件夹划分大体一致，但有两点值得显式固化**，否则会在后续重构中被悄悄侵蚀：

1. **后端对数据层的强耦合**：`app`（API 路由层）调用 `db`（DAO 层）高达 **84 次**，是全仓最强的跨层调用边；其余密集边为 `js→fetch`（53）、`db→dict`（23）、`js→skills-main`（16）。
2. **会话台（💬）前端自成一个凝聚模块**：Leiden 析出独立集群（cluster 102），核心符号 `chatSend` / `renderChat` / `initConversation` 高度内聚，与「💬 会话台」业务功能吻合——但它在 `static/js/` 里并未以独立目录显式隔离。
3. **少数高频枢纽**：`static/js/common.$`（fan_in 90）、`core/fetch.fetch`（63）、`builtins.dict.get`（57）、`core/db/base.get_conn`（36）是被依赖最多的符号，既是复用红利，也是改动时的连锁风险点。

与此同时，图谱是**索引时的快照**，不会随代码自动更新——所以架构事实需要一个"权威锚点 + 更新纪律"，而不是每次都重新跑图。

## Decision

1. **采纳图谱揭示的划分为当前架构基线**。以 `app`（API 路由）/ `core`（业务逻辑 + `core/db` DAO 子包）/ `static`（前端）/ `templates`（服务端渲染骨架）为四块主干边界；`vibecoding/`、`docs/`、`dbview/`、`sql/` 为非运行时工具/文档侧，不计入运行时耦合分析。
2. **后端数据访问统一经 `core/db/` DAO 层**。禁止在 `app.py` 或路由处理函数里直接拼 SQL / 直连 `sqlite3` 绕过 DAO；新增表访问必须落到对应 DAO 模块（`entities.py` / `official.py` / `products.py` / `categories.py` / `traits.py` / `relations.py` / `relation_categories.py` / `aliases.py` / `credentials.py` / `documents.py` / `jobs.py`）。DAO 分层约束由 `/code-review` 在评审时把关。
3. **将会话台前端识别为独立模块（cluster 102）**。后续改动应保持 `chatSend` / `renderChat` / `initConversation` 等相关逻辑的内聚，避免在 `static/js/` 其它视图里散落会话台专有状态；条件允许时考虑迁移到独立子目录（`static/js/conversation/`）。
4. **把代码图谱（`codebase-memory-mcp`）定为架构事实的权威来源**。重大结构改动（新增模块、改 DAO 边界、拆前端）完成后，重索引并据此**更新本 ADR 或新建 ADR**，保持文档与代码同步。
5. **对高频枢纽保持敬畏**：改动 `core/fetch.fetch`、`core/db/base.get_conn`、`static/js/common.$` 等 fan_in ≥ 50 的符号时，默认视为"广受影响"，需先评估下游并优先补测试。

## Consequences

- **正面**
  - 接手者 / agent 有书面基线可据，无需从零读码猜结构；与 `AGENTS.md`、`vibecoding/MCP/`、`docs/codebase-memory-mcp.md` 串成一致的开发入口。
  - DAO 分层约束降低数据库访问散落、SQL 重复、迁移困难的风险。
  - 会话台模块边界被显式承认，后续重构有清晰取舍依据。
- **负面 / 中性**
  - 图谱是快照，需纪律性地"改完重索引"；否则 ADR 与代码会再次漂移。
  - DAO 约束增加少量样板（新表要先写 DAO），但这正是分层应有的成本。
  - `static/js/common.$` 的高 fan_in 提示前端公共层可能过载，留作后续 `/improve-codebase-architecture` 的优化候选（不在本 ADR 解决）。

## 附：关键图谱事实（快照）

| 观察项 | 值 |
|---|---|
| 节点 / 边 | 2690 / 5385 |
| 最强跨层调用 | `app → db` = 84 |
| 其它密集边 | `js → fetch` = 53；`db → dict` = 23；`js → skills-main` = 16 |
| 高 fan_in 符号 | `static/js/common.$` (90)、`core/fetch.fetch` (63)、`builtins.dict.get` (57)、`core/db/base.get_conn` (36) |
| Leiden 主要聚类 | 前端 `static` 集群（103 成员，凝聚 0.93）、`core` 集群（75 / 71）、会话台 UI 集群（cluster 102） |
| 已确认 API 路由 | `/api/jobs`、`/api/chat`、`/api/docs`、`/api/llm/*`、`/api/credentials`、`/api/entities` |
