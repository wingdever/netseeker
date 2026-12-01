# 会话台（对话式知识库问答）设计文档

> 版本：2026-07-23
> 对应代码：`app.py` + `core/kb.py` + `core/llm.py` + 前端 `conversation.js/llm-picker.js`

---

## 1. 定位

会话台是 NetSeeker 的默认首页，提供**基于本地 SQLite 知识库的自然语言检索与问答**。用户输入问题后，系统从结构化知识库中关键词匹配相关条目，若已配置 LLM 则由模型基于检索结果生成自然语言回答（流式输出），否则降级为“检索直答”。

**一句话**：把知识库（实体 / 产品 / 凭证 / 别名 / 文档）变成可对话查询的问答界面。

---

## 2. 端到端数据流

```
用户输入 "硅基流动 免费额度？"
    │
    ▼
[conversation.js] chatSend()
    │ POST /api/chat/stream  {q: "...", model: "84"}
    ▼
[app.py] chat_stream()
    │ 临时切换模型 → llm.set_active("84")
    ▼
[core/kb.py] stream_answer(q)
    │
    ├─ retrieve(q) → 跨 6 表关键词检索 → matches[]
    │     yield {"type":"matches", "matches":[...]}
    │
    ├─ llm.is_configured()? → Yes
    │     │ 构造 system + user prompt（含检索结果上下文）
    │     ▼
    │ [core/llm.py] stream_chat(messages)
    │     │ POST {base_url}/chat/completions (stream=True)
    │     │ 解析 SSE data: 行
    │     ▼
    │     yield ("thinking", "...")  →  {"type":"delta","kind":"thinking","text":"..."}
    │     yield ("answer", "...")    →  {"type":"delta","kind":"answer","text":"..."}
    │     yield {"type":"done","llm":true}
    │
    └─ 恢复原 active 模型
    │
    ▼
[conversation.js] 逐 SSE 事件更新 DOM
    │ _onEvent() → _updateBot() → innerHTML 增量更新
    ▼
用户看到流式输出：引用条目 + 逐字生成的回答
```

---

## 3. 后端 API 端点

### 3.1 `POST /api/chat/stream`（SSE 流式回答，前端实际使用）

**文件**：`app.py` 第 884-915 行

```
请求体：{"q": "问题", "model": "模型实体ID（可选）"}
响应：  text/event-stream
```

处理流程：
1. 若前端传了 `model` 参数，后端临时切换激活模型
2. 调用 `kb.stream_answer(q)` 获取事件生成器
3. 每个事件 dict 序列化为 `data: {...}\n\n` 输出
4. `finally` 块恢复原来的激活模型

**SSE 事件类型**：

| 事件 type | 含义 | 携带字段 |
|-----------|------|----------|
| `matches` | 检索结果（最先发送） | `matches: [{source, title, snippet, link, score}, ...]` |
| `delta` | 生成增量 | `kind: "thinking"\|"answer"`, `text: "..."` |
| `done` | 生成结束 | `llm: true\|false` |
| `error` | 异常兜底 | `message: "..."` |

请求头禁用缓冲：
```python
headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
```

### 3.2 `POST /api/chat`（非流式，备用）

**文件**：`app.py` 第 256-261 行

同步版本，返回 `{answer, matches, llm}`。调用 `kb.answer_query(q)`，前端未使用。

### 3.3 `GET /api/llm/models`

**文件**：`app.py` 第 264-267 行

返回所有可用模型列表 + 当前激活模型：
```json
{"models": [{provider, provider_id, model_id, model_name, key, active}, ...], "active": {...}}
```

### 3.4 `POST /api/llm/switch`

**文件**：`app.py` 第 274-281 行

切换当前激活模型：
```json
请求：{"key": "84"}    // 模型实体 ID
响应：{"ok": true, "active": {...}}
```

---

## 4. 检索层：core/kb.py

### 4.1 `retrieve(q, top=12)`

**文件**：`core/kb.py` 第 42-110 行

跨 5 类结构化数据的纯关键词检索（非向量）：

| 来源 | SQL 表 | 检索字段 | 链接来源 |
|------|--------|----------|----------|
| 厂商实体 | `official_sites` | entity, org, intro, note | domains 首个域名 |
| 性状 | `entity_traits` + `traits` + `official_sites` | entity, tname, metric | domains |
| 免费额度 | `free_products` + `official_sites` | entity, fpname, free_note | url 或 domains |
| 别名 | `entity_aliases` + `official_sites` | entity, alias | 无 |
| 文档 | `documents` | content（逐句） | url |

**分词策略**（第 23-32 行）：
- 英文/数字：2 字符以上连续序列
- 中文：bigram（相邻两字为一组），单字直接保留
- 过滤停用词：`的/了/是/哪些/什么/怎么/如何/吗/呢...`

**评分**（`_score()` 函数，第 35-39 行）：
```
score = sum(1 for token in tokens if token in text.lower())
```
每个 token 出现即计 1 分，无 IDF 加权。去重后取 top-12 返回。

### 4.2 `answer_query(q)`（同步版）

**文件**：`core/kb.py` 第 125-160 行

流程：
1. 调用 `retrieve(q)` → matches
2. 无结果 → 返回“未找到”提示
3. 有 LLM → 构造 system prompt + 检索结果上下文 → `llm.chat()` 生成回答
4. 无 LLM → `_fallback_answer()` 拼接待检索直答文本
5. LLM 异常 → 降级到 fallback 并附带错误信息

**System Prompt**：
> 你是 NetSeeker 知识库的问答助手。只能依据下面提供的“知识库检索结果”回答用户问题，用简体中文、条理清晰地作答；若检索结果不足以回答问题，请明确说明“知识库中未提供该信息”，不要编造事实。可在回答末尾以“来源：”列出引用的条目编号。

### 4.3 `stream_answer(q)`（流式版）

**文件**：`core/kb.py` 第 163-215 行

与 `answer_query` 逻辑相同，但：
- 检索结果作为 `matches` 事件先发出
- LLM 生成改为调用 `llm.stream_chat()`，逐块 yield `delta` 事件
- 推理模型的 `reasoning_content` 映射为 `kind="thinking"`
- 支持无 LLM 降级、LLM 异常降级、整体异常兜底

---

## 5. app.py 辅助检索（_kb_search）

**文件**：`app.py` 第 766-880 行

注意：`core/kb.py` 的 `retrieve()` 和 `app.py` 的 `_kb_search()` 是**两套独立的检索实现**，目前 `stream_answer` 使用的是 `core/kb.py` 版本。

### `_KB_SPEC` 检索规格（第 799-822 行）

定义 5 张表的检索配置：

```python
_KB_SPEC = [
    ("official_sites", "官网库", False, ["entity","domains","note","org","intro"], ...),
    ("free_products",  "额度表", True,  ["name","free_note","url"], ...),
    ("paid_products",  "价目表", True,  ["name","note","url","prices"], ...),
    ("credentials",    "凭证库", False, ["domain","note"], ...),
    ("entity_aliases", "别名表", True,  ["alias"], ...),
]
```

### `_kb_search(conn, q)`（第 825-863 行）

- 对每个 token 在每列上做 `LIKE '%token%'` 匹配
- `CASE WHEN` 累加得 `_score`
- 每表取 top-20，全局按 score 降序返回

### `_kb_answer(q, matches)`（第 866-880 行）

无 LLM 时的 fallback 文本拼接。

---

## 6. LLM 层：core/llm.py

### 6.1 模型 / 厂商数据体系

全部存于 SQLite，数据驱动：

```
类目体系：
  llm_provider（父类目）
    ├── inherit → 聚合平台（如硅基流动）
    └── inherit → 模型厂商（如 OpenAI、DeepSeek）
  llm_model → 具体模型实体

性状体系：
  base_url           → 厂商实体的 API 端点
  model_id           → 模型实体的模型标识符（如 "gpt-4o-mini"）
  is_free            → 是否免费
  provider_entity_id → 模型 → 厂商关联（值为厂商实体 ID）

密钥存储：
  apikeys 表 → provider_id → key
```

### 6.2 激活模型状态

保存在 `config.json`：
```json
{"active": "84"}
```
`active` 值为模型实体 ID（字符串）。

解析优先级（`_resolve()` 第 237-283 行）：
1. 环境变量 `NETSEEKER_LLM_*`（最高优先）
2. 请求指定的 `model_entity_id`
3. `config.json` 中的 `active`
4. 第一个有 `api_key` 的模型（兜底）

### 6.3 关键函数

| 函数 | 说明 |
|------|------|
| `is_configured()` | 检查是否有可用 LLM（环境变量或 DB 中任意有 key 的厂商） |
| `list_models()` | 返回前端模型列表，格式：`[{provider, model_id, model_name, key, active}, ...]` |
| `get_active()` | 返回当前激活模型描述 |
| `set_active(key_str)` | 切换激活模型（写入 config.json） |
| `chat(messages)` | 非流式 OpenAI 兼容调用 |
| `stream_chat(messages)` | 流式 SSE 调用，yield `(kind, text)`，支持 `reasoning_content`（推理模型） |

### 6.4 stream_chat 实现细节

**文件**：`core/llm.py` 第 444-500 行

- 使用标准库 `urllib`（零额外依赖）
- `POST {base_url}/chat/completions`，`stream: true`
- 逐行解析 `data:` 开头的 SSE 行
- 识别 `reasoning_content`（kind="thinking"）和 `content`（kind="answer"）
- 忽略 `[DONE]` 标记

---

## 7. 前端

### 7.1 HTML 模板

**文件**：`templates/views/conversation.html`（21 行）

```html
<section id="view-conversation">
  <div class="page-head">
    <h1>💬 会话台</h1>
    <div class="llm-switcher">
      <select id="llmModel"></select>   <!-- 模型下拉框，动态填充 -->
    </div>
  </div>
  <div class="chat-wrap">
    <div class="chat-log" id="chatLog">...</div>   <!-- 消息列表 -->
    <div class="chat-input">
      <textarea id="chatInput"></textarea>          <!-- 输入框 -->
      <button id="chatSend">发送</button>
    </div>
  </div>
</section>
```

页面入口：`templates/index.html` 第 14 行 `{% include 'views/conversation.html' %}`。
侧边栏入口：`templates/sidebar.html` 第 6 行 `<button data-view="conversation">💬 会话台</button>`。

### 7.2 conversation.js（核心交互）

**文件**：`static/js/conversation.js`（132 行）

**状态管理**：
- `_chat[]`：对话历史数组，存于前端内存（刷新即丢失，不持久化）
- `_currentModel`：当前选中的模型实体 ID

**`chatSend()`**（第 13-56 行）：
1. 读取输入框，推入 user 消息
2. 推入 bot 占位（`loading: true`）
3. 读取模型下拉框值
4. `POST /api/chat/stream`，`body={q, model}`
5. 消费 `ReadableStream`，按 `\n\n` 分块解析 SSE
6. 每块调用 `_onEvent(JSON.parse(payload), idx)`

**`_onEvent(ev, idx)`**（第 58-75 行）：

| ev.type | 处理 |
|---------|------|
| `matches` | 设置引用条目，停止 loading |
| `delta` | 追加 thinking 或 answer 文本 |
| `done` | 标记 LLM 生成状态 |
| `error` | 显示错误消息 |

**渲染**（第 77-128 行）：
- `_msgInner(m)`：生成单条消息 HTML（head + thinking 折叠框 + bubble + cites）
- `_buildMsgEl(m, i)`：创建 DOM 元素
- `_updateBot(idx)`：增量更新最后一条 bot 消息（innerHTML 替换）
- `renderChat()`：全量渲染（发送新消息时）

**事件绑定**（第 130-131 行）：
- 发送按钮 click → `chatSend()`
- 输入框 Enter（非 Shift）→ `chatSend()`

### 7.3 llm-picker.js（模型选择器）

**文件**：`static/js/llm-picker.js`（68 行）

- `loadLlmModels()`：从 `/api/llm/models` 获取模型列表，按 provider 分组渲染 `<optgroup>`，选中 active 模型
- 下拉框 `onchange`：`POST /api/llm/switch` 持久化切换

### 7.4 app.js（启动入口）

**文件**：`static/js/app.js`

- 第 12 行：`import './conversation.js'` → 触发顶层事件绑定
- 第 13 行：`import { initConversation } from './conversation.js'`
- 第 28 行：`initConversation()` → 加载 LLM 模型列表到下拉框
- 第 29 行：`showView('conversation')` → 默认首页设为会话台

### 7.5 CSS 样式

**文件**：`static/css/styles.css` 第 264-298 行

关键样式类：

| 类名 | 用途 |
|------|------|
| `.chat-wrap` | 弹性布局容器，`height: calc(100vh - 170px)` |
| `.chat-log` | 消息滚动区，`overflow-y: auto` |
| `.chat-msg.me` | 用户消息右对齐（蓝色气泡） |
| `.chat-msg.bot` | bot 消息左对齐（灰色气泡） |
| `.chat-bubble` | 气泡样式，`white-space: pre-wrap` |
| `.chat-cites / .cite` | 引用条目卡片 |
| `.chat-input` | 底部输入区 |
| `.chat-think` | 推理过程折叠框（💭 图标） |
| `.chat-typing` | 加载中提示 |
| `.cursor` | 闪烁光标动画 |
| `.chat-mode.on / .chat-mode.off` | LLM / 检索直答 标签 |

---

## 8. 数据库

会话台**不存储对话历史**。它实时检索已有业务表：

| 表 | 用途 |
|----|------|
| `official_sites` | 厂商/实体主表 |
| `free_products` | 免费额度 |
| `paid_products` | 付费价目 |
| `credentials` | 凭证 |
| `entity_aliases` | 实体别名 |
| `entity_traits` | 实体性状关联 |
| `traits` | 性状定义 |
| `documents` | 文档库 |
| `apikeys` | API 密钥 |
| `categories` | 类目（含 llm_provider/聚合平台/模型厂商/llm_model） |
| `category_relations` | 类目继承关系 |

---

## 9. 关键设计决策

1. **对话不持久化**：`_chat` 数组仅存前端内存，刷新即丢失。数据库无 conversation/message 表。

2. **双模式回答**：LLM 配置了就流式生成；没配置就纯检索直答（fallback）。两种模式对前端 SSE 事件格式完全统一。

3. **模型临时切换**：前端传 `model` 参数时，后端临时切换并请求结束后恢复原 active。用户可在不改变全局设置的前提下试用其他模型。

4. **检索是纯关键词匹配**：用 SQL LIKE 实现，非向量检索。中文 bigram 分词。检索结果作为 LLM 上下文注入 prompt（RAG 模式）。

5. **SSE 流式**：标准 `text/event-stream`，前端用 `ReadableStream` + `getReader()` 消费，零额外依赖。

6. **多厂商 LLM**：通过类目体系（llm_provider → 聚合平台/模型厂商）+ 性状（base_url/model_id/provider_entity_id）+ apikeys 表实现，完全数据驱动，无需改代码即可新增厂商和模型。

7. **推理模型支持**：`stream_chat` 识别 `reasoning_content`（kind="thinking"），前端以折叠框展示推理过程。

---

## 10. 文件索引

| 层级 | 文件 | 职责 |
|------|------|------|
| 后端路由 | `app.py` | API 端点 / KB 检索辅助 |
| 检索编排 | `core/kb.py` | `retrieve()` + `stream_answer()` + `answer_query()` |
| LLM 调用 | `core/llm.py` | 多厂商多模型统一接口、stream_chat |
| DB 模式 | `core/db/schema.py` | 建表（无 conversation 表） |
| DB 种子 | `core/db/seed.py` | `seed_llm_categories()` 类目层次 |
| 配置 | `config.json` | `{"active": "模型实体ID"}` |
| 前端 HTML | `templates/views/conversation.html` | 会话台 UI |
| 前端 JS | `static/js/conversation.js` | 消息发送、SSE 消费、渲染 |
| 前端 JS | `static/js/llm-picker.js` | 模型下拉框加载与切换 |
| 前端 JS | `static/js/app.js` | 启动入口 |
| 前端 CSS | `static/css/styles.css` (L264-298) | 会话台样式 |
