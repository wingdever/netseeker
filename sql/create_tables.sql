-- ==============================================
-- NetSeeker 数据库建表脚本
-- ==============================================

-- ------------------------------
-- 任务表：搜索验证任务
-- ------------------------------
CREATE TABLE IF NOT EXISTS jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    topic TEXT,                    -- 搜索主题
    status TEXT,                   -- 任务状态
    overall_score REAL,            -- 总体可信度分数
    num_sources INTEGER,           -- 来源数量
    created_at TEXT,               -- 创建时间
    finished_at TEXT,              -- 完成时间
    error TEXT,                    -- 错误信息
    relevant_count INTEGER,        -- 相关结果数
    off_topic_count INTEGER        -- 无关结果数
);

-- ------------------------------
-- 来源表：搜索到的页面
-- ------------------------------
CREATE TABLE IF NOT EXISTS sources (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id INTEGER,                -- 关联任务ID
    url TEXT,                      -- 页面URL
    domain TEXT,                   -- 域名
    title TEXT,                    -- 页面标题
    status TEXT,                   -- 获取状态
    kind TEXT DEFAULT 'thirdparty',-- 来源类型：thirdparty/official
    sentence_count INTEGER,        -- 句子数量
    error TEXT                     -- 错误信息
);

-- ------------------------------
-- 声明表：从文档中提取的声明
-- ------------------------------
CREATE TABLE IF NOT EXISTS claims (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id INTEGER,                -- 关联任务ID
    text TEXT,                     -- 声明内容
    support_count INTEGER,         -- 支持数量
    credibility REAL,              -- 可信度
    official_confirmed INTEGER DEFAULT 0,  -- 官网确认
    official_domains TEXT,         -- 官网域名
    domains TEXT,                  -- 来源域名
    relevance REAL,                -- 相关性
    relevant INTEGER DEFAULT 1     -- 是否相关
);

-- ------------------------------
-- 文档表：抓取的文档内容
-- ------------------------------
CREATE TABLE IF NOT EXISTS documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id INTEGER,                -- 关联任务ID
    topic TEXT,                    -- 主题
    url TEXT,                      -- 原始URL
    domain TEXT,                   -- 域名
    title TEXT,                    -- 标题
    kind TEXT DEFAULT 'thirdparty',-- 文档类型
    content TEXT,                  -- 正文内容
    summary TEXT,                  -- 摘要
    entity_id INTEGER,             -- 关联实体ID
    category_id INTEGER,           -- 关联类目ID
    created_at TEXT                -- 创建时间
);

-- ------------------------------
-- 实体表：具体时空的具体物质存在
-- ------------------------------
CREATE TABLE IF NOT EXISTS entities (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,            -- 移除 UNIQUE 约束
    description TEXT,  INTEGER             -- 描述
);

-- ------------------------------
-- 凭证表：站点登录凭证
-- ------------------------------
CREATE TABLE IF NOT EXISTS credentials (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    domain TEXT UNIQUE,            -- 域名（唯一）
    cookies TEXT,                  -- Cookies（JSON）
    headers TEXT,                  -- Headers（JSON）
    note TEXT,                     -- 备注
    updated_at TEXT                -- 更新时间
);

-- ------------------------------
-- 实体主表：官网登记
-- ------------------------------
CREATE TABLE IF NOT EXISTS official_sites (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    entity TEXT UNIQUE NOT NULL,   -- 实体名（唯一）
    domains TEXT,                  -- 官方域名（逗号分隔）
    note TEXT,                     -- 分类备注
    org TEXT,                      -- 所属组织/资本
    intro TEXT,                    -- 介绍
    category_id INTEGER            -- 所属类目ID（可空）
);

-- ------------------------------
-- 子产品表：实体的子产品/项目
-- ------------------------------
CREATE TABLE IF NOT EXISTS official_subdomains (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    entity_id INTEGER,             -- 关联实体ID
    name TEXT,                     -- 子产品名称
    url TEXT,                      -- 子产品URL
    kind TEXT DEFAULT '产品',      -- 类型：产品/项目/子品牌/其他
    intro TEXT                     -- 介绍
);

-- ------------------------------
-- 待确认队列：待审核的候选数据
-- ------------------------------
CREATE TABLE IF NOT EXISTS official_pending (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ptype TEXT DEFAULT 'site',     -- 类型：site（新实体）| sub（子产品）
    entity_id INTEGER,             -- 关联实体ID
    domains TEXT,                  -- 域名（JSON，site类型用）
    note TEXT,                     -- 分类（site类型用）
    org TEXT,                      -- 所属组织
    intro TEXT,                    -- 介绍
    name TEXT,                     -- 名称（sub类型用）
    url TEXT,                      -- URL（sub类型用）
    kind TEXT DEFAULT '产品',      -- 类型（sub类型用）
    source TEXT,                   -- 提案来源
    created_at TEXT                -- 创建时间
);

-- ------------------------------
-- 免费额度表
-- ------------------------------
CREATE TABLE IF NOT EXISTS free_products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT,                     -- 产品名
    entity_id INTEGER,             -- 所属实体ID
    free_note TEXT,                -- 免费说明/额度
    url TEXT,                      -- 参考链接
    category_id INTEGER,           -- 所属类目ID（可空）
    created_at TEXT                -- 创建时间
);

-- ------------------------------
-- 付费价目表
-- ------------------------------
CREATE TABLE IF NOT EXISTS paid_products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT,                     -- 产品名
    entity_id INTEGER,             -- 所属实体ID
    url TEXT,                      -- 参考链接
    prices TEXT,                   -- 价格档位（JSON数组）
    note TEXT,                     -- 备注
    category_id INTEGER,           -- 所属类目ID（可空）
    created_at TEXT                -- 创建时间
);

-- ------------------------------
-- 实体别名表
-- ------------------------------
CREATE TABLE IF NOT EXISTS entity_aliases (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    entity_id INTEGER,             -- 关联实体ID
    alias TEXT,                    -- 别名
    UNIQUE(entity_id, alias)       -- 唯一约束
);

-- ------------------------------
-- 类目表
-- ------------------------------
CREATE TABLE IF NOT EXISTS categories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL,     -- 类目名（唯一）
    description TEXT DEFAULT ''    -- 类目说明
);

-- ------------------------------
-- 实体类目关联表（一对多）
-- ------------------------------
CREATE TABLE IF NOT EXISTS entity_categories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    entity_id INTEGER NOT NULL,     -- 关联实体ID
    category_id INTEGER NOT NULL,   -- 关联类目ID
    FOREIGN KEY (entity_id) REFERENCES entities(id) ON DELETE CASCADE,
    FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE CASCADE,
    UNIQUE(entity_id, category_id)  -- 同一实体同一类目只能关联一次
);

-- ------------------------------
-- 类目继承关系表
-- ------------------------------
CREATE TABLE IF NOT EXISTS category_relations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    parent_id INTEGER NOT NULL,    -- 父类目ID
    child_id INTEGER NOT NULL,     -- 子类目ID
    relation_type TEXT NOT NULL DEFAULT 'inherit',  -- 关系类型
    UNIQUE(parent_id, child_id, relation_type)
);

-- ------------------------------
-- 性状表：实体属性定义
-- ------------------------------
CREATE TABLE IF NOT EXISTS traits (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL,     -- 性状名（唯一）
    description TEXT DEFAULT ''    -- 性状说明
);

-- ------------------------------
-- 实体性状关联表
-- ------------------------------
CREATE TABLE IF NOT EXISTS entity_traits (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    entity_id INTEGER NOT NULL,    -- 关联实体ID
    trait_id INTEGER NOT NULL,     -- 关联性状ID
    metric TEXT DEFAULT '',        -- 参数指标
    UNIQUE(entity_id, trait_id)    -- 唯一约束
);

-- ------------------------------
-- 类目性状关联表
-- ------------------------------
CREATE TABLE IF NOT EXISTS category_traits (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    category_id INTEGER NOT NULL,  -- 关联类目ID
    trait_id INTEGER NOT NULL,     -- 关联性状ID
    metric_range TEXT DEFAULT '',  -- 参数指标范围
    UNIQUE(category_id, trait_id)  -- 唯一约束
);

-- ------------------------------
-- 关系表
-- ------------------------------
CREATE TABLE IF NOT EXISTS relations ( 
    id INTEGER PRIMARY KEY AUTOINCREMENT, 
    name TEXT NOT NULL, 
    description TEXT
);

-- ------------------------------
-- 符号表
-- ------------------------------
CREATE TABLE IF NOT EXISTS symbols (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    description TEXT DEFAULT ''
);


-- ------------------------------
-- 关系类目关联表
-- ------------------------------
CREATE TABLE IF NOT EXISTS relation_categories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    relation_id INTEGER NOT NULL,     -- 关联关系ID
    category_id INTEGER NOT NULL,     -- 关联类目ID
    FOREIGN KEY (relation_id) REFERENCES relations(id) ON DELETE CASCADE,
    FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE CASCADE,
    UNIQUE(relation_id, category_id)  -- 同一关系同一类目只能关联一次
);

-- ------------------------------
-- 实体关联表
-- ------------------------------

CREATE TABLE IF NOT EXISTS entity_relations ( 
    id INTEGER PRIMARY KEY AUTOINCREMENT, 
    entity_id INTEGER NOT NULL, 
    relationship_id INTEGER NOT NULL, 
    to_entity_id INTEGER NOT NULL, 
    FOREIGN KEY (entity_id) REFERENCES entities(id), 
    FOREIGN KEY (relationship_id) REFERENCES relations(id), 
    FOREIGN KEY (to_entity_id) REFERENCES entities(id) 
);

-- ------------------------------
-- API密钥表
-- ------------------------------
CREATE TABLE IF NOT EXISTS apikeys (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    provider_id INTEGER NOT NULL,  -- 关联厂商实体ID
    key TEXT NOT NULL,             -- API密钥
    UNIQUE(provider_id, key)       -- 唯一约束
);

-- ------------------------------
-- 索引优化
-- ------------------------------
-- 为常用查询创建索引
CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status);
CREATE INDEX IF NOT EXISTS idx_sources_job_id ON sources(job_id);
CREATE INDEX IF NOT EXISTS idx_sources_domain ON sources(domain);
CREATE INDEX IF NOT EXISTS idx_claims_job_id ON claims(job_id);
CREATE INDEX IF NOT EXISTS idx_documents_entity_id ON documents(entity_id);
CREATE INDEX IF NOT EXISTS idx_documents_category_id ON documents(category_id);
CREATE INDEX IF NOT EXISTS idx_official_sites_entity ON official_sites(entity);
CREATE INDEX IF NOT EXISTS idx_free_products_entity_id ON free_products(entity_id);
CREATE INDEX IF NOT EXISTS idx_free_products_category_id ON free_products(category_id);
CREATE INDEX IF NOT EXISTS idx_paid_products_entity_id ON paid_products(entity_id);
CREATE INDEX IF NOT EXISTS idx_paid_products_category_id ON paid_products(category_id);
CREATE INDEX IF NOT EXISTS idx_entity_aliases_alias ON entity_aliases(alias);
CREATE INDEX IF NOT EXISTS idx_entity_traits_entity_id ON entity_traits(entity_id);
CREATE INDEX IF NOT EXISTS idx_entity_traits_trait_id ON entity_traits(trait_id);
CREATE INDEX IF NOT EXISTS idx_category_relations_parent ON category_relations(parent_id);
CREATE INDEX IF NOT EXISTS idx_category_relations_child ON category_relations(child_id);

-- ------------------------------
-- 初始化数据（可选）
-- ------------------------------
-- INSERT INTO categories(name, description) VALUES
--     ('大语言模型 API', '提供大语言模型调用的API服务'),
--     ('多模态模型', '支持图像、语音等多模态输入的模型'),
--     ('向量数据库', '用于存储和检索向量嵌入的数据库'),
--     ('AI 应用', '基于AI技术的各类应用服务');

-- INSERT INTO traits(name, description) VALUES
--     ('上下文长度', '模型支持的最大上下文窗口大小'),
--     ('API 调用方式', '支持的API调用协议'),
--     ('免费额度', '免费使用的额度限制'),
--     ('价格', '付费使用的价格信息');
