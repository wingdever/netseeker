# VibeCoding 技能库

基于 Matt Pocock 的工程技能体系，为智能体提供专业的软件开发生命周期支持。

## 技能架构

### 一、工程类技能 (Engineering)

#### 用户调用型技能

| 技能名称 | 功能描述 | 使用场景 |
|---------|---------|---------|
| **ask-matt** | 技能路由器 | 不确定使用哪个技能时 |
| **grill-with-docs** | 深度需求访谈 + 领域建模 | 有代码库时明确需求 |
| **triage** | 问题分类处理流程 | 处理外部报告的bug和需求 |
| **improve-codebase-architecture** | 代码库架构扫描与改进 | 维护代码库健康 |
| **setup-matt-pocock-skills** | 首次配置 | 新项目初始化 |
| **to-spec** | 对话转规范文档 | 会话结束后生成规范 |
| **to-tickets** | 规范拆分工单 | 多会话大型项目 |
| **implement** | 按规范开发 | 执行具体开发任务 |
| **wayfinder** | 大型项目规划 | 复杂项目路线图 |

#### 模型调用型技能

| 技能名称 | 功能描述 | 使用场景 |
|---------|---------|---------|
| **prototype** | 一次性原型验证 | 验证设计方案可行性 |
| **diagnosing-bugs** | 系统性bug诊断 | 复杂/间歇性bug定位 |
| **research** | 深度研究报告 | 需要权威资料支持 |
| **tdd** | 测试驱动开发 | 开发新功能或修复bug |
| **domain-modeling** | 领域模型构建 | 统一项目术语 |
| **codebase-design** | 模块设计规范 | 设计高质量模块 |
| **code-review** | 双轴代码审查 | 代码质量保障 |
| **resolving-merge-conflicts** | git冲突解决 | 处理合并冲突 |

### 二、生产力类技能 (Productivity)

#### 用户调用型

| 技能名称 | 功能描述 |
|---------|---------|
| **grill-me** | 无代码库的深度需求访谈 |
| **handoff** | 会话上下文传递 |
| **teach** | 多会话教学 |
| **writing-great-skills** | 技能编写指南 |

#### 模型调用型

| 技能名称 | 功能描述 |
|---------|---------|
| **grilling** | 通用访谈循环（底层技能） |

## 核心工作流程

### 标准开发流程 (Idea → Ship)

```
┌─────────────────────────────────────────────────────────────────┐
│                    主流程: Idea → Ship                          │
├─────────────────────────────────────────────────────────────────┤
│  1. /grill-with-docs  → 明确需求，构建领域模型                   │
│         ↓                                                      │
│  2. 判断是否需要可运行答案                                        │
│     ├─ 是 → /handoff → /prototype → /handoff → 继续              │
│     └─ 否 → 继续                                                │
│         ↓                                                      │
│  3. 判断是否多会话项目                                            │
│     ├─ 是 → /to-spec → /to-tickets → /implement(逐个工单)        │
│     └─ 否 → /implement(直接)                                     │
│         ↓                                                      │
│  4. /implement 内部执行 /tdd → /code-review → 提交              │
└─────────────────────────────────────────────────────────────────┘
```

### 入口场景

| 场景 | 推荐技能 |
|-----|---------|
| Bug堆积 | `/triage` → `/implement` |
| 定位困难Bug | `/diagnosing-bugs` |
| 大型/模糊项目 | `/wayfinder` → `/to-spec` |
| 代码库维护 | `/improve-codebase-architecture` |

## 安装与配置

### 方法一：使用 skills.sh（推荐）

```bash
npx skills@latest add mattpocock/skills
```

技能库不随本仓库分发；clone 后按方法一重新安装。

### 首次配置

安装后，运行初始化技能进行配置：

```
/setup-matt-pocock-skills
```

配置项包括：
- 问题追踪器选择（GitHub/GitLab/本地文件）
- Triage标签设置
- 文档保存位置

## 使用示例

### 示例1：开发新功能

```
/grill-with-docs
# 回答一系列问题，明确需求
/to-spec
# 生成规范文档
/to-tickets
# 拆分工单
/implement
# 开始开发（自动调用TDD和Code Review）
```

### 示例2：修复复杂Bug

```
/diagnosing-bugs
# 进入诊断循环：复现→最小化→假设→验证→修复→回归测试
```

### 示例3：跨会话协作

```
/handoff
# 当前会话压缩为文档
# 打开新会话，引用该文档
/implement
# 在新会话中继续开发
```

## 上下文管理

| 命令 | 作用 | 适用场景 |
|-----|------|---------|
| `/handoff` | 跨会话传递 | 需要分支会话或上下文已满 |
| `/compact` | 同会话压缩 | 阶段结束，无需保留完整历史 |

## 技术栈

- 前端：HTML + CSS + JavaScript ES6
- 后端：Python
- 数据库：SQLite3
- 技能格式：SKILL.md + agents/openai.yaml

## 目录结构

```
vibecoding/
├── README.md                   # 交互原则、技能清单与 Idea→Ship 流程
├── CONTEXT.md                  # 项目说明、领域术语、ADR 与数据模型
└── .scratch/                   # 本地议题与工单目录
```

`Skills/`（第三方技能库）与 `MCP/`（含本机路径的 MCP 配置）为本地保留、不追踪的目录，clone 后按「安装与配置」及 `docs/codebase-memory-mcp.md` 自行取得。

## 注意事项

1. **首次使用前必须运行 `/setup-matt-pocock-skills`**
2. 保持会话上下文清洁，在 `/to-tickets` 前避免压缩
3. 智能区限制（约120k token），必要时使用 `/handoff`
4. `/to-tickets` 生成的工单无需再次 triage
5. 技能支持自定义修改，可根据团队需求调整