# Neo4j 图中间层（设计）

## 定位
数据流动：`网页 → markdown → json/csv → Neo4j（图中间层）→ SQLite3（泛用关系库）`

Neo4j 是信息流动与存储的中间层：结构化数据先进入图，再流向 SQLite；
SQLite 也能按自身数据反写 Neo4j（双向同步，后续步骤实现）。

## 为何是中间层而非终点
- **SQLite** 负责「泛用架构的关系存储」（实体主表、类目、性状、产品、别名、
  文档、任务等），是查询/服务层。
- **Neo4j** 负责「图形态」：只保存**实体（Entity 节点）+ 关系（边）**这一对
  核心概念，便于图遍历、路径发现、社区发现（APOC / GDS）。**不把 SQLite 的
  表结构镜像为多种节点标签**——类目/性状/产品/子域等不再单独建节点，而是
  作为实体的属性或实体之间的关系语义承载。
- 二者保存同一份事实的不同投影；约束（唯一键）保证两端可对齐。

## 节点 / 关系模型（精简：仅实体 + 关系）

图模型只包含两个核心概念，**不镜像 SQLite 表结构**：

- **节点 `Entity`**（唯一标签）：被图谱化的任意实体（官网/组织/类目/产品等
  皆可，靠 `type` 属性区分语义，而不是用不同标签拆分）。统一约束键：
  `sqlite_id`（IS UNIQUE，对齐回 SQLite）、`name`（查找索引）。
  关键属性：`name`、`sqlite_id`、`type`（如 official_site / category / product）、
  `org`、`intro`、其它自由属性。
- **关系（边）**：实体之间的任意语义关系，类型由数据驱动，例如
  `BELONGS_TO` / `RELATED_TO` / 抽取得到的 predicate 等，**连接两端都是
  Entity 节点**。关系无需预建约束。

示例：
- `(:Entity {type:'official_site'})-[:BELONGS_TO]->(:Entity {type:'category'})`
- `(:Entity)-[:RELATED_TO]->(:Entity)`  —— 自由抽取/推导的关系

> 不再有独立的 `Category` / `Trait` / `Product` / `Subdomain` 节点标签；这些
> 语义如果进入图，统一以 `Entity` 节点 + 关系或属性表达。

## 约束 / 索引
见 `core/graph/schema.py`：仅对 `Entity` 节点的 `sqlite_id` 建 `IS UNIQUE`
约束（MERGE 幂等写入锚点），并对 `name` 建查找索引。关系无需约束。
（数据库名使用社区版默认 `neo4j`，无需改名。）

## 本步交付（基础设施 + 连接层）
- `docker-compose.yml`：neo4j:5 服务（7474/7687、认证、APOC、卷、健康检查；
  数据库名用社区版默认 `neo4j`）
- `requirements.txt`：补充 `neo4j` 驱动
- `core/graph/neo4j_client.py`：单例驱动 + 按 database 的会话 + 连通性校验 +
  通用 CREATE/MERGE/查询/索引/统计（兼容既有 `kg_service` 调用）
- `core/graph/schema.py`：幂等创建约束与索引（仅 `Entity`，`python -m core.graph.schema`）
- `Makefile`：`neo4j-up` / `neo4j-down` / `neo4j-logs` / `graph-init`
- `app.py` 启动：Neo4j 就绪则建 schema，否则仅告警（不阻塞主应用）

## 后续步骤（不在本步）
1. **SQLite → Neo4j 增量同步**：以 `sqlite_id` 做 `MERGE`，把 SQLite 中的实体
   （如 official_sites，以及需要进图的类目/产品等）统一写为 `Entity` 节点，
    它们之间的关系（category_id 归属、抽取的三元组等）写为 Entity 之间的边，
    **不再为 categories / traits / products / subdomains 单独建节点**。
2. **Neo4j → SQLite 反写**：把图算法产出（社区、路径、候选新关系）回流 SQLite。
3. **接入导入流水线**：在 `import_pending.apply_pending()` / `import_csv` 的确认
    环节挂接「同时写 Neo4j」，实现你描述的「json/csv → Neo4j → SQLite」链路。
