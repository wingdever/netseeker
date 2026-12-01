# CSV 批量导入（服务器固定路径）

> `pending.csv`、`config.json`、`pending_llm_api.csv`、`refuse.csv` 为本地运行时数据，不随仓库分发；需按本文件说明自行创建。

把要推送的知识写成 `netseeker/imports/pending.csv`，并在同目录
`config.json` 里用 `{"target_table":"表名"}` 指明本次要导入的目标表，
然后在网页端「📥 CSV 导入」点「解析 pending.csv」预览，逐条
**确认**（写入目标表）/ **驳回**（流入 `refuse.csv`）。

- 外键列（实体 / 类目 / 性状）直接写**显示名**即可，后端自动解析成 id；
  缺失的实体 / 类目 / 性状会在确认时自动新建（预览中标「将新建 ✓」）。
- 表头（第一行）必须是下面各表约定的列名。字段顺序无关，可缺列（缺则留空）。
- `domains`、`prices` 这类 JSON 字段，既支持 JSON 数组字符串，也支持逗号分隔的纯文本。
- Excel 另存为 UTF-8 CSV 时带 BOM，已兼容。

---

## 各目标表的 CSV 表头约定

### official_sites · 官网实体
`entity,domains,note,org,intro`
- `entity` 必填（实体规范名，UNIQUE）
- `domains`：`["a.com","b.com"]` 或 `a.com,b.com`

### official_subdomains · 子产品/项目
`entity,name,url,kind,intro`
- `entity`=显示名（自动解析/新建）；`name` 必填；`kind` 默认「产品」

### free_products · 免费额度
`entity,name,free_note,url`
- `entity`=显示名；`name` 必填

### paid_products · 付费价目
`entity,name,url,prices,note`
- `prices`：`[{"label":"连续包月","price":"25元/月","note":""}]`（JSON）

### entity_aliases · 实体别名
`entity,alias`
- `entity`=规范实显示名；`alias`=别名（必填）

### categories · 类目
`name,description`
- `name` 必填（UNIQUE）

### traits · 性状
`name,description`
- `name` 必填（UNIQUE）

### category_relations · 类目继承关系
`parent,child,relation_type`
- `parent`/`child`=类目显示名；`relation_type` 默认 `inherit`

### entity_traits · 实体性状关联
`entity,trait,metric`
- `entity`=实体显示名；`trait`=性状显示名；`metric`=该实体的参数指标

### category_traits · 类目性状关联
`category,trait`
- `category`=类目显示名；`trait`=性状显示名

---

## 示例

`config.json`
```json
{"target_table":"free_products"}
```

`pending.csv`
```csv
entity,name,free_note,url
智谱,GLM-4.7-flash,免费调用,https://open.bigmodel.cn
月之暗面,Kimi 智能助手,每日免费额度,https://kimi.moonshot.cn
```

解析后点「全部确认」即可一次性写入「免费额度」表（实体不存在会自动新建）。
