-- ============================================================
-- 将「类目含『模型』」下的实体 整理为 具体模型类目
-- 作用：① 编入类目  ② 关联实体  ③ 关联其它类目(inherit)
-- 说明：本次【不】写入 category_traits（性状后续单独处理）
--       原因：app 当前只认显式 category_traits，不会沿 inherit 自动合并父性状
-- 幂等：所有写入均用 INSERT OR IGNORE，
--       依赖 categories.name(UNIQUE) / entity_categories(UNIQUE(entity_id,category_id))
--            / category_relations(UNIQUE(parent_id,child_id,relation_type))，可重复执行
-- 用法：sqlite3 netseeker.db < dbview/import_model_categories.sql
-- ============================================================

-- 用会话级 TEMP 表派生（不写入 DB 文件，仅本次会话可见）
DROP TABLE IF EXISTS _tmp_me;
CREATE TEMP TABLE _tmp_me AS
SELECT
  e.id AS entity_id,
  CASE
    WHEN instr(e.name, ' API By ') > 0
    THEN substr(e.name, 1, instr(e.name, ' API By ') - 1)
    ELSE e.name
  END AS model_name,
  ec.category_id AS type_category_id
FROM entities e
JOIN entity_categories ec ON ec.entity_id = e.id
JOIN categories c          ON c.id = ec.category_id
WHERE c.name LIKE '%模型%';

-- 每个模型名 → 唯一类型类目（已验证每个模型仅属一个类型类目；MIN 仅为稳定取值）
DROP TABLE IF EXISTS _tmp_mt;
CREATE TEMP TABLE _tmp_mt AS
SELECT model_name, MIN(type_category_id) AS type_category_id
FROM _tmp_me
GROUP BY model_name;

-- (1) 编入类目：把 32 个去重模型名插入 categories
INSERT OR IGNORE INTO categories (name, description)
SELECT DISTINCT
       m.model_name,
       '具体模型类目（由 netseeker 自动派生；父类型见 category_relations）'
FROM _tmp_me m;

-- (2) 关联实体：每个模型类目 ↔ 其对应的 API 实体
--     （跨提供方自动归并：DeepSeek-OCR 同时链上 SiliconFlow、xfyun 两个实体，但只建一个类目）
INSERT OR IGNORE INTO entity_categories (entity_id, category_id)
SELECT me.entity_id, c.id
FROM _tmp_me me
JOIN categories c ON c.name = me.model_name;

-- (3) 关联其它类目：每个模型作为「类型类目」的子类（inherit 继承）
INSERT OR IGNORE INTO category_relations (parent_id, child_id, relation_type)
SELECT mt.type_category_id, c.id, 'inherit'
FROM _tmp_mt mt
JOIN categories c ON c.name = mt.model_name;

-- ===================== 以下为只读校验 =====================
SELECT '新编入模型类目数' AS 检查项, COUNT(*) AS 数量
FROM categories
WHERE description LIKE '具体模型类目（由 netseeker 自动派生%';

SELECT c.name AS 模型类目,
       p.name AS 父类型类目,
       (SELECT COUNT(*) FROM entity_categories ec WHERE ec.category_id = c.id) AS 关联实体数
FROM categories c
JOIN category_relations r ON r.child_id = c.id
JOIN categories p          ON p.id = r.parent_id
WHERE c.description LIKE '具体模型类目（由 netseeker 自动派生%'
ORDER BY p.name, c.name;
