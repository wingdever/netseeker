# CONTEXT.md — NetSeeker

> 单上下文（single-context）领域文档入口。工程技能在探索代码库前应先读本文件与 `docs/adr/`。更完整的术语与数据模型见 `vibecoding/CONTEXT.md`。

## 项目是什么

NetSeeker 是一个**认证引擎 + 知识库**系统：从多源（官网、文档、网页）采集说法，做跨源交叉验证，产出带可信度的调查报告；并提供基于本地知识库的会话台（问答）、数据台，以及实体 / 类目 / 性状 / 关联等管理界面。

技术栈：FastAPI + Jinja2 服务端渲染（前端），SQLite3 存储，可接入免费 LLM API 做问答与摘要。

## 入口文档

- `README.md` — 项目总纲（认证引擎原理、知识库体系、快速开始、目录结构）。
- `docs/` — 数据库操作指南、参数表、免费 LLM API、搜索 API，以及 `docs/design/conversition.md`（会话台设计）。
- `vibecoding/CONTEXT.md` — 项目说明、领域术语表、ADR、数据模型（开发智能体的深度上下文）。
- `docs/adr/` — 架构决策记录（ADR）。

## 术语表（glossary，初稿）

- **实体（entity）**：被认证 / 管理的对象（如某个 AI 模型），存于 `entities` 表。
- **性状（trait）**：实体的属性 / 参数（如上下文窗口、价格），存于 `traits` 与 `category_traits`。
- **类目（category）**：实体的分类节点，支持继承（`category_relations`, relation_type='inherit'）。
- **官方源（official）**：实体对应的官方网站 / 文档 URL。
- **认证任务（job）**：一次跨源采集 + 交叉验证 + 报告的任务，落 `jobs` 表与 `reports/`。

> 术语以 `vibecoding/CONTEXT.md` 为准；新增术语请走 `/domain-modeling`。

## ADR

见 `docs/adr/`。新增架构决策请在该目录按 `NNNN-<slug>.md` 编号创建。
