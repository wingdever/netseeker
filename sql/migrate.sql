-- ------------------------------
-- 实体-官网关联表
-- ------------------------------
CREATE TABLE IF NOT EXISTS entity_official_sites (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    entity_id INTEGER NOT NULL,    -- 关联实体表ID
    official_site_id INTEGER NOT NULL,  -- 关联官网登记表ID
    relation_type TEXT DEFAULT 'main',  -- 关系类型：main（主官网）/branch（分支）/other（其他）
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(entity_id, official_site_id),
    FOREIGN KEY(entity_id) REFERENCES entities(id),
    FOREIGN KEY(official_site_id) REFERENCES official_sites(id)
);

-- 将官网登记的实体迁移到通用实体表
INSERT OR IGNORE INTO entities(name, description, category_id)
SELECT 
    entity AS name,
    intro AS description,
    category_id
FROM official_sites
WHERE entity IS NOT NULL AND entity != '';

-- 建立实体与官网的关联
INSERT OR IGNORE INTO entity_official_sites(entity_id, official_site_id, relation_type)
SELECT 
    e.id AS entity_id,
    os.id AS official_site_id,
    'main' AS relation_type
FROM official_sites os
JOIN entities e ON os.entity = e.name;


-- ==============================================
-- 将 official_subdomains 迁入实体表
-- ==============================================

-- 1. 创建实体-子产品关联表
CREATE TABLE IF NOT EXISTS entity_subdomains (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    parent_entity_id INTEGER NOT NULL,
    sub_entity_id INTEGER NOT NULL,
    original_subdomain_id INTEGER,
    kind TEXT DEFAULT '产品',
    url TEXT,
    intro TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(parent_entity_id, sub_entity_id),
    FOREIGN KEY(parent_entity_id) REFERENCES entities(id),
    FOREIGN KEY(sub_entity_id) REFERENCES entities(id)
);

-- 2. 迁移子产品到实体表
INSERT OR IGNORE INTO entities(name, description)
SELECT name AS name, intro AS description
FROM official_subdomains
WHERE name IS NOT NULL AND name != '';

-- 3. 建立父子实体关联
INSERT OR IGNORE INTO entity_subdomains(
    parent_entity_id, 
    sub_entity_id, 
    original_subdomain_id,
    kind, 
    url, 
    intro
)
SELECT 
    parent_e.id AS parent_entity_id,
    sub_e.id AS sub_entity_id,
    os.id AS original_subdomain_id,
    os.kind AS kind,
    os.url AS url,
    os.intro AS intro
FROM official_subdomains os
JOIN entities parent_e ON os.entity_id = parent_e.id
JOIN entities sub_e ON os.name = sub_e.name;

-- 4. 创建索引
CREATE INDEX IF NOT EXISTS idx_entity_subdomains_parent ON entity_subdomains(parent_entity_id);
CREATE INDEX IF NOT EXISTS idx_entity_subdomains_sub ON entity_subdomains(sub_entity_id);

-- ==============================================
-- 脚本结束
-- ==============================================

-- ==============================================
-- 将免费额度表迁移到实体表
-- ==============================================

-- ==============================================
-- 重新建立实体与免费产品的关联
-- ==============================================


-- 1. 创建实体-免费产品关联表
CREATE TABLE IF NOT EXISTS entity_free_products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    entity_id INTEGER NOT NULL,
    product_entity_id INTEGER NOT NULL,
    original_free_product_id INTEGER,
    free_note TEXT,
    url TEXT,
    category_id INTEGER,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(entity_id, product_entity_id),
    FOREIGN KEY(entity_id) REFERENCES entities(id),
    FOREIGN KEY(product_entity_id) REFERENCES entities(id)
);

-- 1. 将免费产品名称重新迁移到实体表
INSERT OR IGNORE INTO entities(name, description, category_id)
SELECT 
    name AS name,
    free_note AS description,
    category_id
FROM free_products
WHERE name IS NOT NULL AND name != '';

-- 2. 重新建立关联关系
INSERT OR IGNORE INTO entity_free_products(
    entity_id, 
    product_entity_id, 
    original_free_product_id,
    free_note, 
    url, 
    category_id
)
SELECT 
    parent_e.id AS entity_id,
    product_e.id AS product_entity_id,
    fp.id AS original_free_product_id,
    fp.free_note AS free_note,
    fp.url AS url,
    fp.category_id AS category_id
FROM free_products fp
JOIN entities parent_e ON fp.entity_id = parent_e.id
JOIN entities product_e ON fp.name = product_e.name;

-- ==============================================
-- 脚本结束
-- ==============================================
