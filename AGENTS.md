# AGENTS.md

本文件为接手 NetSeeker 的开发智能体（agent）提供项目级约定。配套工程技能见 `vibecoding/README.md`（基于 Matt Pocock 工程技能库，clone 后按其中说明自行安装）。

## Agent skills

### Issue tracker

议题与规格（spec / PRD）以本地 markdown 文件存于 `.scratch/<feature>/`（每个功能一个目录；规格为 `spec.md`，工单为 `issues/NN-<slug>.md`）。See `docs/agents/issue-tracker.md`。

### Triage labels

五个规范 triage 角色，标签字符串与角色名一致：`needs-triage`、`needs-info`、`ready-for-agent`、`ready-for-human`、`wontfix`。See `docs/agents/triage-labels.md`。

### Domain docs

单上下文（single-context）：根目录一个 `CONTEXT.md` 加 `docs/adr/`；探索代码库前应先读这些。See `docs/agents/domain.md`。

### Code graph

代码知识图谱由 `codebase-memory-mcp` 提供（已对 netseeker 全量索引，2690 节点 / 5385 边）。探索代码、查函数定义、画架构、追调用链前，先读使用手册：`docs/codebase-memory-mcp.md`。

---

## 持续开发约定（vibecoding）

若要对 NetSeeker 继续做开发，请先阅读 `vibecoding/` 目录再动手，保持「对话 → 规范 → 开发 → 评审」节奏：

1. `vibecoding/README.md` — 交互原则（先问后答、只读不写、数据库操作优先 SQL 脚本）与技能清单。
2. `vibecoding/README.md` — 技能清单与 Idea→Ship 流程。
3. 按需加载工程技能，例如 `/grill-with-docs`（明确需求）、`/to-spec`（产出规范）、`/implement`（开发）、`/code-review`（评审）。
