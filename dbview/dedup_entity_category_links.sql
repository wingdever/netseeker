-- ============================================================
-- 消除「实体 → 上级(祖先)类目」的冗余关联
-- 原则：若实体同时挂在 类目B 与 类目A，且 A 是 B 的继承祖先
--       （A ⊃ B，沿 category_relations inherit 传递），则实体→A 是多余的
--       —— 就像「麻雀是鸟」就不必再说「麻雀是动物」
--       → 删除「实体→A(上级)」的链接，保留「实体→B(最具体)」
-- 幂等：DELETE 删除后该行即不存在，重跑影响 0 行；仅删除 inherit 链上的祖先链接
-- 用法：sqlite3 netseeker.db < dbview/dedup_entity_category_links.sql
-- ============================================================

-- 递归求出所有 (后代类目, 祖先类目) 对：anc_id 是 desc_id 的继承祖先
WITH RECURSIVE anc(desc_id, anc_id) AS (
  SELECT child_id, parent_id
  FROM category_relations
  WHERE relation_type = 'inherit'
  UNION ALL
  SELECT a.desc_id, r.parent_id
  FROM anc a
  JOIN category_relations r
    ON r.child_id = a.anc_id AND r.relation_type = 'inherit'
),
-- 待删除集合：实体同时挂在 desc_id 与其祖先 anc_id 上 → anc_id 这条链接冗余
redundant(entity_id, category_id) AS (
  SELECT DISTINCT ec.entity_id, anc.anc_id
  FROM entity_categories ec
  JOIN anc ON anc.desc_id = ec.category_id
  WHERE EXISTS (
    SELECT 1 FROM entity_categories ec2
    WHERE ec2.entity_id = ec.entity_id
      AND ec2.category_id = anc.anc_id
  )
)

-- (1) 执行删除：消掉实体与更上级类目的冗余关联
DELETE FROM entity_categories
WHERE EXISTS (
  SELECT 1 FROM redundant r
  WHERE r.entity_id   = entity_categories.entity_id
    AND r.category_id = entity_categories.category_id
);

-- ===================== 以下为只读校验 =====================
-- 重跑本脚本时，下面这个数应为 0（冗余已清空）
WITH RECURSIVE anc(desc_id, anc_id) AS (
  SELECT child_id, parent_id
  FROM category_relations
  WHERE relation_type = 'inherit'
  UNION ALL
  SELECT a.desc_id, r.parent_id
  FROM anc a
  JOIN category_relations r
    ON r.child_id = a.anc_id AND r.relation_type = 'inherit'
),
redundant(entity_id, category_id) AS (
  SELECT DISTINCT ec.entity_id, anc.anc_id
  FROM entity_categories ec
  JOIN anc ON anc.desc_id = ec.category_id
  WHERE EXISTS (
    SELECT 1 FROM entity_categories ec2
    WHERE ec2.entity_id = ec.entity_id
      AND ec2.category_id = anc.anc_id
  )
)
SELECT COUNT(*) AS 剩余冗余链接数 FROM redundant;
