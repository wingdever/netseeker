# Codebase Memory MCP 使用文档（netseeker）

> 本文档说明如何在 netseeker 项目中使用 `codebase-memory-mcp`：它是什么、当前配置、netseeker 的索引现状，以及各工具在 netseeker 开发中的实战用法。
> 配套：工程技能体系见 `AGENTS.md`；架构决策记录目录 `docs/adr/`（格式见 `docs/adr/README.md`）。

## 1. 它是什么

`codebase-memory-mcp` 是一个把代码库索引成**知识图谱**的 MCP 服务器。

- **节点（nodes）**：函数、类、路由（Route）、变量等代码符号。
- **边（edges）**：调用（calls）、导入（import）、继承、相似（similarity）、语义（semantic）等关系。

索引之后，开发智能体（agent）可以用图查询来"理解"代码——找定义、画架构、追调用链、做跨文件用法分析——而不是靠逐文件 `grep` 和人肉阅读。这对 netseeker 这种 `core/` 包 + `api/` 路由 + `core/db/` 子包、约 290 个 Python 文件的项目尤其有用。

## 2. 当前配置状态

`codebase-memory-mcp` **已经配置在用户级** `~/.workbuddy/mcp.json`，无需任何改动，netseeker 工作区即可调用其工具：

```json
{
  "mcpServers": {
    "codebase-memory-mcp": {
      "command": "<codebase-memory-mcp 可执行文件路径>",
      "args": []
    }
  }
}
```

> 这是**用户级**配置（`configSource: "user"`），对该账号下所有工作区可见。若要改成仅 netseeker 项目级，可移到 `netseeker/.workbuddy/mcp.json`（本项目当前未这样做）。

## 3. netseeker 索引现状

最近一次对 netseeker 全量索引的结果：

| 项 | 值 |
|---|---|
| 项目名（project） | `home-wing-Workspace-netseeker` |
| 节点数 | 2690 |
| 边数 | 5385 |
| 索引模式 | `full`（含相似/语义边） |
| 状态 | `indexed` |
| 已排除目录 | `.venv`、`__pycache__`、`core/__pycache__`、`core/db/__pycache__`、`api/__pycache__` |

### 3.1 如何（重新）索引

出现以下情况时建议重索引：项目结构大改、装了新依赖、或想换索引模式。

让 agent 执行 MCP 工具 `index_repository`，关键参数：

| 参数 | 说明 |
|---|---|
| `repo_path` | **必填**。填 netseeker 仓库的本地绝对路径 |
| `mode` | `full` / `moderate` / `fast` / `cross-repo-intelligence`（默认 `full`）<br>• `full`：全部文件 + 相似/语义边（最全、最慢，**开发辅助推荐**）<br>• `moderate`：过滤后文件 + 相似/语义边<br>• `fast`：过滤后文件，无相似/语义（最快）<br>• `cross-repo-intelligence`：跨项目匹配 Routes/Channels，需配 `target_projects` |
| `target_projects` | 仅 `cross-repo-intelligence` 模式用；`["*"]` 表示所有已索引项目 |
| `name` | 覆盖派生的项目名（含非 ASCII 时会编码） |
| `persistence` | 默认 `false`；设 `true` 会写 `.codebase-memory/graph.db.zst` 压缩产物，供团队 bootstrap（队友免全量重索引） |

自然语言示例（直接告诉 agent）：

> "用 `full` 模式重新索引 netseeker"
> "把 netseeker 索引用 `persistence: true` 跑一遍，生成可共享的图谱产物"

## 4. 可用工具与 netseeker 实战

下面每个工具都给出**用途 + netseeker 实战问法 + 关键参数**。实战问法是对 agent 说的自然语言，agent 会把它翻译成对应 MCP 调用。

### 4.1 `get_architecture` — 架构总览

- **用途**：一眼看清包 / 服务 / 依赖 / 项目结构；含 **Leiden 社区检测**，能浮现"事实上的模块边界"（往往和文件夹划分不一致）。
- **netseeker 实战**：
  - "画出 netseeker 的架构，重点看 `core/` 和 `api/` 的边界"
  - "netseeker 有哪些主要模块，各自负责什么"
- **关键参数**：`aspects`（如 `['all']`）；`file_path`（可选，把分析限定到某目录前缀，如 `core/db/`）。

### 4.2 `search_graph` — 找定义 / 概念（首选）

- **用途**：按名字或语义找函数、类、路由、变量。三种模式：
  - `query='...'`（BM25 全文 + camelCase 拆分 + 结构标签加权）——**自然语言发现首选**。
  - `name_pattern='.*regex.*'`——正则精确匹配（如 `'.*Crawler.*'`）。
  - `semantic_query=[...]`——向量余弦语义搜索，能跨词桥接（搜 `publish` 可命中 `send`）。
- **netseeker 实战**：
  - "netseeker 的爬虫入口在哪"
  - "会话台 `/api/chat` 的处理逻辑是哪个函数"
  - "找所有处理官方站点验证的代码"
- **注意**：结果上限 `limit`（默认 200），返回含 `total` 与 `has_more`；`has_more=true` 时翻页（`offset += limit`）。先用 `label` / `file_pattern` / `min_degree` 收窄再翻页。

### 4.3 `query_graph` — 复杂多跳 / Cypher

- **用途**：写 Cypher 做跨服务、聚合、复杂度热点分析。
- **netseeker 实战**：
  - "列出所有 cyclomatic 复杂度 ≥ 10 的函数"
  - "哪些函数有未受保护的递归（`unguarded_recursion`）"
- **关键参数**：直接传 Cypher 字符串。硬上限 10 万行，宽查询务必加 `LIMIT`，或用 `search_graph` + 分页替代。

### 4.4 `trace_path` — 追调用链 / 数据流

- **用途**：三种模式——
  - `calls`：调用者 / 被调用者。
  - `data_flow`：值传播，每跳带参数。
  - `cross_service`：跨 HTTP / 异步 Route 节点。
- **netseeker 实战**：
  - "从 `app.py` 的某个路由追到 `core/db` 的 DAO，画调用链"
  - "会话台问答的数据怎么从请求流到 LLM（`core/llm.py`）"

### 4.5 `get_code_snippet` — 读源码

- **用途**：先 `search_graph` 拿到 `qualified_name`，再用它读源码。
- **netseeker 实战**：
  - "读 `core/crawler.py` 里 `Crawler.fetch` 的完整实现"
- **关键参数**：接受完整 `qualified_name`（精确匹配）或短函数名（歧义时返回候选）。

### 4.6 `get_graph_schema` — 图谱结构

- **用途**：查看节点标签、边类型，了解"能查什么"。初次接手或写 Cypher 前先看一眼。

### 4.7 `search_code` — 图增强的文本搜索

- **用途**：先用 grep 找文本模式，再用图谱去重 / 排序（定义优先、热门函数其次、测试最后）。
- **networks 实战**："在所有 `.py` 里搜 `entity_official_sites`，并告诉我它们在哪些函数里、是否为核心定义"

### 4.8 `index_repository` — 索引（见第 3 节）

## 5. 与 netseeker 的 ADR 体系对接

索引时工具提示 `adr_present: false`（netseeker 尚无 ADR 入库）。建议工作流：

1. 跑 `get_architecture(aspects=['all'])` 探查 netseeker 的实际模块边界与依赖。
2. 让 agent 把稳定的架构决策沉淀到 `docs/adr/`（编号 `NNNN-<slug>.md`，格式见 `docs/adr/README.md`）。
3. 后续会话 agent 读 `docs/adr/` 即可延续架构上下文。

这正好和 `setup-matt-pocock-skills` 建立的 `docs/adr/` 体系打通——图谱负责"代码事实"，ADR 负责"决策理由"。

> 实例：首篇 ADR 已落地——[`docs/adr/0001-architecture-baseline.md`](./adr/0001-architecture-baseline.md)（采纳图谱揭示的模块边界与耦合为基线架构，含 DAO 分层约束与会话台模块边界）。

## 6. 典型工作流示例（直接对 agent 说）

1. "用 `get_architecture` 给我 netseeker 的模块地图"
2. "`core/crawler.py` 和 `api/search_routes.py` 是怎么连起来的？画调用链"
3. "找所有写数据库的地方，确认是否符合 `core/db/` 的 DAO 约定"
4. "会话台（conversation）功能涉及哪些文件？列出来并简述各自职责"
5. "把 `core/kb.py` 的问答逻辑和 `core/llm.py` 的接入封装的关系画出来"

## 7. 维护与注意

- **重索引时机**：结构大改 / 新增大依赖 / 切索引模式后。图谱是**索引时的快照**，不会随代码自动更新；改完代码要重索引才准。
- **团队共享**：`persistence: true` 生成 `.codebase-memory/graph.db.zst`，队友可 bootstrap 免全量重索。
- **排除项**：默认已排除 `.venv` 与 `__pycache__`，无需手管。
- **性能**：`full` 模式对大仓较慢；日常改动后用 `fast` 或 `moderate` 重索更快，`full` 留给需要语义检索的场景。
- **配置位置**：当前在用户级 `~/.workbuddy/mcp.json`；若要仅限 netseeker，可迁到 `netseeker/.workbuddy/mcp.json`。
