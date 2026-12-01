# Architecture Decision Records (ADR)

本目录记录 NetSeeker 的架构决策（Architecture Decision Records）。

## 格式约定

- 每个决策一个文件，按递增编号命名：`NNNN-<slug>.md`（如 `0001-sqlite-as-datastore.md`）。
- 文件结构建议：
  - 标题：`ADR-<NNNN>: <主题>`
  - `## Status`：Proposed / Accepted / Deprecated / Superseded by ADR-XXXX
  - `## Context`：为何要做这个决策（背景与约束）
  - `## Decision`：决定是什么
  - `## Consequences`：后果（正面 / 负面 / 中性）
- 由 `/domain-modeling`（经 `/grill-with-docs`、`/improve-codebase-architecture`）在术语或决策确定时**惰性创建**——不要为了凑数而提前创建空 ADR。

## 已归档 ADR

| 编号 | 主题 | 状态 | 文件 |
| --- | --- | --- | --- |
| ADR-0001 | 架构基线 — 模块边界与耦合约束（基于代码知识图谱） | Accepted | [0001-architecture-baseline.md](./0001-architecture-baseline.md) |
