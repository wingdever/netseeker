# NetSeeker · AI驱动的互联网搜索引擎

> 本地 Web 应用：输入**话题 / 关键词** → 多源抓取正文 → **跨源交叉验证**可信度；
> 并配套一套结构化的**知识库**（实体 / 产品 / 类目 / 性状），用于登记、检索与对话式问答。

NetSeeker 同时服务于两件相关但又独立的事：

1. **信息认证引擎** —— 给一个话题，自动抓取多家来源的正文，用 TF-IDF 跨源聚类，
   评估「这个说法被多少独立来源印证」，给出可量化的可信度。
2. **结构化知识库** —— 把「谁是某实体的官网」「它有什么免费/付费产品」「某类目涵盖哪些性状」
   这类事实沉淀成可检索、可问答的本地数据库（SQLite）。

两者共享同一套前端与 API；知识库也可作为认证引擎「官网核验轨」的权威来源。

---

## 仓库原则与首次构建

仓库只追踪第一来源：源码、SQL 脚本与人工维护的文档。运行时数据、生成物、外部副本与第三方 vendor 不入库；clone 后按本节自行取得或生成。

### 首次构建

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
uvicorn app:app --host 127.0.0.1 --port 8000
```

可选图中间层：`make neo4j-up && make graph-init`；Neo4j 不可用时应用正常启动并仅告警。

### 需自行取得的外部依赖与数据

- **vis-network 10.1.0**（Apache-2.0 / MIT）：图谱台力导向可视化库，UMD 文件 `vis-network.min.js` 与 `vis-network.min.css` 不入库。按名称与版本从生态自行取得后放回 `static/npm/vis-network/`。引用点：`templates/views/graph.html` 的 `<script>` 预载、`static/js/graph.js` 的兜底加载；缺失时图谱台加载失败，其余功能不受影响。
- **Matt Pocock 工程技能库**：`vibecoding/Skills/` 不入库，按 `vibecoding/README.md` 的「安装与配置」重新安装；`vibecoding/MCP/` 含本机路径，按 `docs/codebase-memory-mcp.md` 自行配置。
- **运行时数据**：`imports/pending.csv`、`imports/config.json`、`imports/pending_llm_api.csv`、`config.json`、`netseeker.db` 由使用过程生成；CSV 表头见 `imports/README.md`。

### 文档地图

- `README.md` — 功能、架构、数据台与仓库构建说明。
- `CONTEXT.md`、`docs/adr/` — 项目上下文与架构决策记录。
- `INSTALL_GUIDE.md` — 安装指南。
- `docs/agents/` — 议题、triage 与领域文档约定。
- `docs/codebase-memory-mcp.md` — 代码知识图谱使用手册。
- `docs/search_api.md`、`docs/free-llm-api.md`、`docs/{siliconflow,xunfei,zhipu}-free-models.md`、`docs/parameters.md`、`docs/database-guide.md` — 搜索 API、LLM API 与数据库参考。
- `docs/neo4j.md`、`docs/design/neo4j-intermediate-layer.md`、`docs/design/conversition.md` — 图中间层与会话台设计。
- `imports/README.md` — CSV 导入表头约定。
- `vibecoding/README.md`、`vibecoding/CONTEXT.md`、`vibecoding/.scratch/` — 开发规约与议题工单。

### 已知后果

- `adopted/` 的外部采纳副本、`dbview/` 的离线调研文档、`reports/` 的任务报告不随仓库分发。
- `vibecoding/Skills/` 与 `vibecoding/MCP/` 不在 clone 中；开发规约入口为 `vibecoding/README.md`。
- 图谱台依赖自行取得的 vis-network；CSV 导入与待确认队列依赖自备的 `imports/` 数据文件。
- `pending.sql` 不在仓库中，数据台提供 SQL 控制台，可在其中执行等价语句。

---

## 功能总览

| 模块 | 入口（左侧导航） | 说明 |
| --- | --- | --- |
| 认证引擎 | 📋 任务台 | 输入话题 → 抓取 → 跨源聚类 → 可信度仪表 + 每条说法的支持来源 |
| 知识库·实体 | 🏷️ 实体表 | 官网库 / 凭证库 / 产品表 / 额度表 / 价目表 五个子标签 |
| 类目 | 🗂️ 类目表 | 给实体/产品打类目标签，支持类目间「继承」关系 |
| 性状 | 🧬 性状表 | 用「性状」描述实体的指标维度，并关联实体 + 填写参数 |
| 关系 | 🔗 关系表 | 定义关系类型（`relations` / `relation_categories`），并建立实体间关系（`entity_relations`） |
| 关联 | 📎 关联表 | 为类目关联它涵盖的性状维度（`category_traits`） |
| 别名 | 🔖 别名表 | 同一实体的多种叫法（如「B站」↔「哔哩哔哩」） |
| 知识库问答 | 💬 会话台 | 对知识库做自然语言检索与问答 |
| 数据台 | 🗄️ 数据台 | SQL 控制台（含快捷 CRUD）+ CSV 批量导入 |
| 元工程 | 🛠️ 元工程 | 项目自述面板（技术栈 / 项目文件浏览器 / 最近改动 / 说明） |
| 图谱台 | 🕸️ 图谱台 | Neo4j 知识图谱：实体 / 关系查询与可视化（开发中，见「当前状态」） |
| 符号表 | § 符号表 | 项目符号（标识符）登记与检索 |
| 方法表 | 🧩 方法表 | search / fetch / extract / verify / 官网核验轨 的流程说明与可调参数 |
| 文档库 | 📚 文档库 | 已抓取 / 关联文档的检索与管理 |
| 浏览器 | 🌐 浏览器 | 项目文件浏览器（只读目录树 + 文件预览） |

---

## 当前状态（2026-08-09）

> 本 README 的其余部分按「功能总览 + 目录详解」组织，含历史演进说明；本节记录截至当前的项目实际状态，若与下文冲突，以本节为准。

- **仓库**：`.gitignore` 只追踪第一来源；构建与自行取得的依赖见「仓库原则与首次构建」。
- **架构基线**：ADR-0001（`docs/adr/0001-architecture-baseline.md`）基于代码知识图谱（codebase-memory-mcp）固化模块边界：`app`（路由）/ `core`（业务 + `core/db` DAO）/ `static`（前端）/ `templates`（服务端渲染）。后端访问数据库一律经 `core/db/` DAO 层，禁止在路由里直连 SQLite。
- **进行中：Neo4j 图中间层**（设计见 `docs/design/neo4j-intermediate-layer.md`）：
  - 定位：数据流动 `网页 → markdown → json/csv → Neo4j（图中间层）→ SQLite（泛用关系库）`；Neo4j 只保存 `Entity` 节点 + 关系边（统一标签 `Entity`，靠 `type` 属性区分语义），以 `sqlite_id` 作为与 SQLite 对齐的唯一键。
  - 已落地：`core/graph/`（`neo4j_client` / `kg_service` / `kg_pipeline` / `schema`）、`/api/kg/*` 路由（`api/kg_routes.py`）、`docker-compose.yml`（Neo4j 5 + APOC）、Makefile 目标（`neo4j-up` / `neo4j-down` / `neo4j-logs` / `graph-init`）、图谱台视图（`templates/views/graph.html` + `static/js/graph.js`）；app 启动时若 Neo4j 就绪则自动建 schema，否则仅告警（不阻塞主应用）。
  - 未完成：SQLite → Neo4j 增量同步（`MERGE` 写 Entity 节点 + 边）、Neo4j → SQLite 反写、导入流水线挂接（`import_pending` / `import_csv` 确认时同时写 Neo4j）。
- **其它模块**：B 站采集模块（`core/bilibili.py` + `api/bilibili_routes.py` + `bilibili_videos` 表）、符号表（`core/db/symbols.py` + `static/js/symbols.js` + `templates/views/symbols.html`）、API Keys / 凭证管理（`apikeys` 表）。

---

## 快速开始

```bash
cd netseeker
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
uvicorn app:app --host 127.0.0.1 --port 8000
# 浏览器打开 http://127.0.0.1:8000
```

- 搜索层可插拔：默认 Bing（本环境 DuckDuckGo / Google 常被网络拦截）。
  换源可设 `SEARCH_PROVIDER=bing` 或扩展 `core/search.py` 实现 DuckDuckGo / Google / 付费 API。
- 数据库默认 `netseeker.db`（本地 SQLite），可用环境变量 `NETSEEKER_DB` 指定路径。
- （可选）图中间层：`make neo4j-up && make graph-init`；Neo4j 不可用时应用正常启动并仅告警。

---

## 目录结构

```
netseeker/
├── app.py                # FastAPI：API + 静态页面 + 后台抓取/验证管线 + 知识库/CSV/会话/元工程路由
├── api/                  # 挂载到 /api 的子路由（search / bilibili / kg）
├── core/
│   ├── search.py         # 搜索抽象（默认 Bing，免 API key）
│   ├── fetch.py          # 抓取 + 按域名带凭证 + 正文提取（trafilatura，回退 BeautifulSoup）
│   ├── extract.py        # 中英文句子切分
│   ├── verify.py         # TF-IDF 跨源聚类与可信度评分（双轨 + 防假共识）
│   ├── official.py       # 官网核验轨：解析官方域名 → 站内抓取
│   ├── report.py         # 由任务数据生成 Markdown 调查报告
│   ├── import_csv.py     # CSV 批量导入子系统（独立路由，register(app) 挂载）
│   ├── graph/            # Neo4j 图中间层（neo4j_client / kg_service / kg_pipeline / schema）
│   └── db/               # SQLite DAO 子包：任务/来源/说法/凭证/知识库全表 + 幂等迁移 + 种子数据
├── imports/
│   └── README.md         # CSV 导入的表头与示例说明（数据文件由使用者自备）
├── templates/            # Jinja2 页面骨架（index.html + sidebar + 视图局部模板）
├── static/
│   ├── js/               # 27 个 ES 模块（app.js 主逻辑 + 各视图模块）
│   └── css/styles.css    # 样式
├── docker-compose.yml    # 可选 Neo4j 5 服务（图中间层）
├── netseeker.db          # 运行后生成的本地数据库
└── requirements.txt
```

> 注：`verify.py` 中 `similarity_threshold=0.42` 可按语料微调（调高→更严格、聚类更少；调低→更易合并）。

---

## 目录与文件结构详解（补充）

> 上方「目录结构」仅列出了部分模块且部分已演进。本节补充README尚未覆盖或已变化的目录与文件，按职责归类说明，便于快速定位。

### 后端核心 `core/`（实际是一个 Python 包）

上方把 `core/db.py` 写成单文件，并已列出 `search.py / fetch.py / extract.py / verify.py / official.py / report.py / import_csv.py / db.py`。实际 `core/` 是一个包，除这几个外还包含：

| 文件 | 职责 |
| --- | --- |
| `core/__init__.py` | 包入口，对外聚合 `db / search / fetch / extract / verify / official / report / summarize / kb / llm` 等子模块（即 `app.py` 的 `from core import ...`） |
| `core/crawler.py` | 网页爬虫：URL 发现 + 站点地图解析 + 链接跟随，供 `api/search_routes.py` 调用 |
| `core/search_index.py` | 本地全文检索索引（网页入库与检索），对应早期「爬虫 + 全文检索」架构 |
| `core/kb.py` | 知识库检索与问答逻辑，支撑「💬 会话台」`/api/chat` |
| `core/llm.py` | 大模型接入封装（免费 LLM API，详见 `docs/free-llm-api.md` 及三家模型文档） |
| `core/summarize.py` | 文本 / 报告摘要生成 |
| `core/import_pending.py` | 「待确认队列」`official_pending` 的确认 / 驳回落地逻辑（与 `import_csv.py` 互补） |
| `core/bilibili.py` | B 站搜索 / 采集逻辑（经 `api/bilibili_routes.py` 暴露） |
| `core/graph/` | Neo4j 图中间层：`neo4j_client`（连接层）、`kg_service`（实体 / 关系 CRUD）、`kg_pipeline`（文本 / 抓取结果入图）、`schema`（约束与索引） |

此外 `core/db/` 是一个**数据库子包**（已取代单文件 `db.py`），包含：

- `schema.py`：建表与幂等迁移（`CREATE TABLE IF NOT EXISTS`）
- `seed.py`：种子数据（实体、别名、LLM 类目等，启动时幂等预置）
- `base.py`：连接 / 基类管理
- 按表拆分的 DAO 模块：`entities.py`、`official.py`、`products.py`、`categories.py`、`traits.py`、`relations.py`、`relation_categories.py`、`aliases.py`、`credentials.py`、`documents.py`、`jobs.py`、`symbols.py`、`bilibili.py`

### 搜索 / 爬虫 API `api/`

- `api/search_routes.py`：挂载到 `/api` 的路由，提供网页爬取（`POST /api/crawl`，按 URL + 站点地图发现并建立索引）与本地检索相关接口。与 `core/crawler.py`、`core/search_index.py` 配合，是早期「互联网搜索引擎」能力的 HTTP 入口。
- `api/bilibili_routes.py`：B 站搜索 / 保存 / 历史管理接口（`/api/bilibili/*`），数据落 `bilibili_videos` 表。
- `api/kg_routes.py`：知识图谱接口（`/api/kg/*`），对接 `core/graph/kg_service` 的实体 / 关系创建与查询。

### 数据库脚本 `sql/`

SQL 资源：

- `sql/create_tables.sql`：建表脚本（jobs / sources / claims 等认证引擎表，以及实体 / 官网 / 产品 / 类目 / 性状等），可独立重建结构。
- `sql/migrate.sql`：历史迁移（如将 `official_sites` 实体迁移到通用 `entities` 表，并建立 `entity_official_sites` 关联）。
- `sql/update.sql`：常用查询模板（按 `entity_id` 取性状及参数、聚合所有实体性状等），含 `?` 占位符，供数据台 / 调试复用。

### 模型知识库维护台 `dbview/`

一套**离线整理并导入「AI 模型」知识**的工作区（非运行时必需）：

- `*.sql`：导入 / 清洗脚本——`import_model_categories.sql`（导入模型类目）、`create_model_url_entities.sql`（建模型 ↔ 文档 URL 实体）、`merge_duplicate_traits.sql`（合并重复性状，traits 由 34→30）、`dedup_entity_category_links.sql`（按「麻雀原则」去掉实体到祖先类目的冗余链接）。

> 模型清单与逐模型调研文档（CSV / Markdown）是离线调研产物，不随仓库分发；SQL 脚本可在数据台手动执行。

### 前端：`templates/`（服务端渲染）+ `static/`（静态资源）

上方「目录结构」把前端写成 `static/index.html` 单页应用；实际页面由 **FastAPI + Jinja2 服务端渲染**：

- `templates/index.html`：页面骨架（含 sidebar 与各视图容器）。
- `templates/sidebar.html`：左侧导航。
- `templates/modals.html`：通用弹窗。
- `templates/views/`（16 个局部模板，其中 15 个接入导航，`bilibili.html` 为独立页）：`conversation.html`（会话台）、`entities.html`（实体表）、`tasks.html`（任务台）、`aliases.html`（别名表）、`data.html`（数据台）、`categories.html`（类目表）、`traits.html`（性状表）、`relations.html`（关系表）、`symbols.html`（符号表）、`cattraits.html`（类目性状 / 关联表）、`graph.html`（图谱台）、`methods.html`（方法表）、`meta.html`（元工程）、`docs.html`（文档页）、`browser.html`（文件浏览器）、`bilibili.html`（B 站采集页）。
- `static/` **仅存放前端资源**：`css/`（样式）、`js/`（27 个 ES 模块，含 `app.js` 主逻辑与各视图模块），不再承担页面骨架。

### 产出与结果 `reports/`

认证引擎每次任务可导出 Markdown 调查报告，落盘到 `reports/`，命名形如 `job-<id>.md`，包含整体可信度、来源清单、各跨源说法及评分。该目录是运行时产物目录，不随仓库分发。

### 测试预留 `test-results/`

当前为空，预留用于存放测试 / 验证产物（如 `make test` 的输出或报告）。

### 智能体技能库 `vibecoding/`

> 📌 **给接手本项目的开发智能体（持续 vibecoding 的入口）**：若要对 NetSeeker 继续做开发，请**先阅读 `vibecoding/README.md` 再动手**，以保持一致的「对话 → 规范 → 开发 → 评审」节奏：
> 1. 先读 `vibecoding/README.md`（交互原则：先问后答、只读不写、数据库操作优先 SQL 脚本；技能清单与 Idea→Ship 流程）；
> 2. 按需要加载技能，例如 `/grill-with-docs` 明确需求、`/to-spec` 产出规范、`/implement` 开发、`/code-review` 评审；
> 3. 技能安装方式见 `vibecoding/README.md` 的「安装与配置」（`npx skills@latest add mattpocock/skills`）。
>
> `vibecoding/` 是独立于运行时的技能工具箱，遵循它即可持续、规范地推进本项目。

一套**独立于运行时应用的「VibeCoding 技能库」**，基于 Matt Pocock 工程技能体系，为智能体（或开发者）提供软件开发生命周期支持（需求访谈、领域建模、TDD、代码评审、跨会话 handoff 等）：

- `README.md`：交互原则、技能架构与使用示例（工程类 / 生产力类技能清单、Idea→Ship 流程）。
- `CONTEXT.md`：项目说明文档与领域术语、ADR、数据模型。
- `.scratch/`：本地议题与工单目录。

> 第三方技能库 `Skills/` 与含本机路径的 `MCP/` 不随仓库分发，按上文「安装与配置」自行取得。

> 该目录是「给开发智能体用的工具箱」，与 NetSeeker 运行时的搜索 / 知识库逻辑无直接耦合，可单独阅读或裁剪。

### 项目文档 docs/

与代码同仓的补充说明文档（非运行时必需，供开发者 / 智能体阅读）：

- `docs/codebase-memory-mcp.md`：代码知识图谱 `codebase-memory-mcp` 的详细使用手册（工具实战、索引维护、MCP 配置示例）——探索 netseeker 代码、画架构、追调用链前先看它。
- `docs/adr/`：架构决策记录（ADR）目录，格式见 `docs/adr/README.md`（由 `setup-matt-pocock-skills` 建立，图谱管「代码事实」、ADR 管「决策理由」）。

### 根目录其它文件

- `Makefile`：常用任务——`make install`（装依赖）、`make run`（后台启动，默认端口 **8014**，与上方「快速开始」示例的 8000 不同）、`make stop`、`make test`、`make clean`、`make format`、`make lint`。
- `netseeker.db` / `netseeker.db.bak-YYYYMMDD-HHMMSS`：本地 SQLite 数据库及其自动备份。

`config.json`（当前激活的模型 id）与 `pending.sql` 不在仓库中；前者由应用运行时生成，后者为一次性幂等迁移脚本。

---

## 认证引擎原理

### 双轨抓取
每个话题产出两类来源的句子：
- **第三方轨（thirdparty）**：对话题做开放搜索得到的多条结果。
- **官网核验轨（official）**：先解析话题里命中的实体的官方域名（见 `core/official.py`），
  再在官方域内搜索对应页面并抓取。聚合站/百科（百度百科、知乎、维基等）会被**黑名单过滤**，
  避免「第三方内容披着官方外衣」污染验证。

### 管线
```
search(topic)          → [第三方 URL]
resolve_official_domains → 官方域名（命中注册表则直接用；否则搜“实体名 官网”兜底）
official_pages         → [官方 URL]
fetch + extract        → 每 URL 取正文、切句（每源上限 60 句，并发上限 5）
verify(items, topic)   → TF-IDF 字符 n-gram 聚类 → 每条「说法」的可信度
```

### 可信度怎么算
- 每个聚类 = 一条「说法」；`support_count` = 支持它的**不同内容来源（去重后）域名**数量。
- 评分：`≥3 源=1.0（高）` / `2 源=0.6` / `1 源=0.15（未交叉验证）`。
- **官方印证**是独立强信号：若某说法也被官方来源陈述，`credibility = max(base, 0.85)`。
- 整体可信度 = 按支持数加权的各**相关**说法评分均值（`_overall`）。

### 防「假共识」两道闸门（`verify.py`）
1. **话题相关性过滤**：每条说法的代表向量与「话题向量」做余弦相似度，
   低于 `relevance_threshold=0.06` 判为离题，给低地板分 `0.05` 并**剔除出整体评分**。
   （避免 Bing 返回词典页等不相干文本被误当成广泛共识。）
2. **镜像站去重**：统计不同域名的 token 并集 Jaccard，超过 `MIRROR_JACCARD=0.70` 视为同一出处，
   只算一个来源。（避免转载/镜像网络把同一段话复制七份伪装成七方共识。）

### 报告导出
结果页点「⬇️ 导出 Markdown 报告」→ 后端 `/api/jobs/{id}/report` 生成
概览 / 来源清单 / 各条跨源说法及可信度的 Markdown 下载。

---

## 知识库体系

以 **`official_sites`（实体主表，带自增 `id`）** 为中枢；子产品、免费/付费产品、待确认队列、别名
都用 `entity_id` 外键关联它。改名只动主表一行，引用自动跟随（历史文本名已在幂等迁移中升级为 `entity_id`）。

| 表 | 作用 |
| --- | --- |
| `official_sites` | 实体主表：实体名(UNIQUE)、官方域名、分类、所属/资本、介绍、可空 `category_id` |
| `official_subdomains` | 子产品/项目/子品牌（按 `entity_id` 关联） |
| `free_products` | 免费额度（含参考链接） |
| `paid_products` | 付费价目（多档 `prices` JSON，含参考链接） |
| `official_pending` | 待确认队列：助手搜到的候选，等用户确认/驳回 |
| `entity_aliases` | 别名 → 规范实体（搜索时别名也能命中） |
| `categories` | 类目（UNIQUE），如「大语言模型API」 |
| `category_relations` | 类目继承关系（parent→child，自动防环） |
| `traits` | 性状维度（如「上下文长度」「是否支持函数调用」） |
| `entity_traits` | 实体 ↔ 性状 关联 + 该实体的参数指标 `metric` |
| `category_traits` | 类目 ↔ 性状 关联（某类目涵盖哪些性状维度） |

### 待确认队列工作流
知识库主要由「助手搜索补充、用户逐个确认」维护：候选落入 `official_pending`
（类型 `site`=新实体/补域名，`sub`=子产品），在「实体表 → 官网库」的待确认面板里
**确认**（合并进正式表）/ **驳回**（丢弃）。手动录入仅作兜底。队列有去重，已存在的不重复提案。

### 别名解析
搜索话题时，`entity_aliases` 让别名也能命中规范实体（如输入「B站」命中「哔哩哔哩」）。
各业务表只存规范实体的 `entity_id`，改名不丢失关联。

### 预置种子数据
`db.seed_official_sites()` 在启动时幂等预置 40+ 常见实体（腾讯/阿里/OpenAI 等）的官方域名、
子产品、别名映射；已存在的不覆盖，用户手动登记的内容安全。重复实体（如「B站」/「哔哩哔哩」）
会在 `consolidate_known_aliases()` 中合并为规范实体。

---

## 会话台（知识库问答）

`/api/chat` 对知识库（官网库 / 额度表 / 价目表 / 凭证库 / 别名表）做关键词检索，
按命中字段数排序，返回自然语言回答 + 引用条目。`_KB_SPEC` 定义了每类表的检索列、
标题/摘要/链接生成方式。知识库为空时引导用户先去各表补充信息。

> 当前为「关键词召回 + 摘要」，非语义级问答；如需更强的理解，可后续接大模型做断言抽取与比对。

---

## 数据台（🗄️）

### SQL 控制台
直接对本地 SQLite 执行 SQL：
- `SELECT` / `PRAGMA` / `WITH` / `EXPLAIN` / `VALUES` 直接执行；
- `INSERT` / `UPDATE` / `DELETE` / DDL 等**写入操作会二次确认**（`need_confirm` → 前端确认后带 `confirm=true` 重发）。
- 「快捷 CRUD」按表自动生成增改表单，免写 SQL。

### CSV 批量导入
把要推送的知识写成 `netseeker/imports/pending.csv`，在同目录 `config.json` 写
`{"target_table":"表名"}` 指明目标表；在「📥 CSV 导入」点「解析」预览，逐条
**确认**（写入目标表）/ **驳回**（流入 `refuse.csv`）。

- 外键列（实体 / 类目 / 性状）直接写**显示名**，后端自动解析成 `id`；缺失的实体/类目/性状在确认时自动新建（预览标「将新建 ✓」）。
- 表头（首行）必须是各表约定列名，字段顺序无关、可缺列；`domains`/`prices` 等 JSON 字段支持 JSON 数组或逗号分隔纯文本。
- 支持的目标表与表头约定见 `imports/README.md`（官网实体 / 子产品 / 免费额度 / 付费价目 / 别名 / 类目 / 性状 / 继承关系 / 实体性状 / 类目性状）。
- 数据文件不随仓库分发，clone 后按 `imports/README.md` 自备。

---

## 元工程（🛠️）

「🛠️ 元工程」页只读展示项目自述，数据来自 `/api/meta`：
- **技术栈**：运行环境与依赖。
- **项目文件浏览器**：可交互只读目录树（排除 `.venv`/`.git` 等），点击文件夹下钻、点击文件预览（默认渲染 README.md）。
- **最近改动**：`git log`（非 git 仓库时优雅降级为「无记录」）。
- **记忆与配置概览**：记忆目录文件列表 + 各业务表行数。
- **项目说明**：本面板顶部一段概述（来自 `/api/meta` 的 `overview` 字段），
  一句话讲清定位、认证管线、知识库设计。

后端 `meta_info()` 还尝试读取 `../infocrawler/.workbuddy/memory` 作为记忆概览（路径不存在时为空）。

---

## 重要假设与局限

1. **「低可信度」≠「假」**：只衡量是否被其他独立来源印证。单方来源 = 0.15，表示「暂未交叉验证」，不代表错误。
2. **MVP 不做语义级「矛盾检测」**：当前只标记「仅单源/低共识」的说法；真正的相互冲突
   （A 说有、B 说无）需要后续用大模型抽取断言再比对，预留为增强项。
3. **相似度阈值**：`verify.py` 中 `similarity_threshold=0.42`，可按语料微调。
4. **搜索源**：默认 Bing（本环境 DuckDuckGo/Google 被网络拦截）。换源改 `SEARCH_PROVIDER` 或扩展 `core/search.py`。
5. **登录站点**：cookie/header 方式是通用做法，覆盖大多数「带会话即可访问」的站点；
   纯 JS 渲染的 SPA 可能需要 Playwright（当前为可选增强，未内置）。
6. **礼貌与合规**：并发上限 5、单源句子上限 60；未强制校验 robots.txt，批量抓取前请自行确认目标站点允许。
7. **凭证安全**：cookie/header 以明文存于本地 SQLite，仅本机使用，**勿提交到仓库**。

---

## 已知待办 / 路线图

- ✅ **🧩 方法表已实现**：导航「方法表」为两栏布局（左侧菜单 + 右侧内容），收录 search / fetch / extract / verify / 官网核验轨 的流程说明与可调参数（环境变量、并发上限、各类阈值）。
- 🔜 **Neo4j 图中间层后续**：SQLite → Neo4j 增量同步（实体以 `sqlite_id` MERGE 为 Entity 节点、关系写为边）、Neo4j → SQLite 反写、在 `import_pending` / `import_csv` 确认环节挂接同步（详见「当前状态」与设计文档）。
- 🔜 **矛盾检测**：引入大模型抽取断言并比对，标记 A/B 相互冲突的说法。
- 🔜 **SPA 抓取**：为纯 JS 渲染站点接入 Playwright。
- 🔜 **语义问答**：会话台从关键词召回升级为语义级（接 embedding / 大模型）。

---

## 安全与合规

- 所有数据存于**本地 SQLite**，仅本机使用；凭证明文存储，**切勿提交到任何仓库**。
- 抓取并发与单源上限已在代码中限定（5 / 60），批量抓取前请确认目标站点允许。
- SQL 控制台可直接读写数据库，写入操作强制二次确认。

---

## License

MIT License — see `LICENSE`.
