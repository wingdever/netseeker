-- ============================================================
-- 合并重复性状（麻雀原则：两个近义性状合为一个）
-- 来源：用户 2026-07-24 指定（保留项 / 删除项）
--   (4 上下文长度)      -> 保留 31 上下文窗口
--   (5 最大输出长度)    -> 保留 32 最大输出 Tokens
--   (9 结构化JSON)       -> 保留 36 结构化输出
--   (6 函数工具调用)    -> 保留 34 Function_Call
-- 处理范围：category_traits / entity_traits / entity_traits_v0 / traits
-- 幂等性：重跑时各 DELETE/UPDATE 影响 0 行，可重复执行
-- 注意：trait 4 在 entity_traits / entity_traits_v0 也有引用，必须一并重指
-- ============================================================

-- ---------- 通用合并逻辑（每对：先删重复行 → 再重指 → 最后删定义） ----------
-- 先删「类目/实体 已同时挂 K」的 D 行，避免 UNIQUE 冲突；再 UPDATE 剩余的 D 行为 K

-- ① 上下文长度(4) -> 上下文窗口(31)  【category_traits + entity_traits + entity_traits_v0 三表】
DELETE FROM category_traits
 WHERE trait_id = 4
   AND category_id IN (SELECT category_id FROM category_traits WHERE trait_id = 31);
UPDATE category_traits SET trait_id = 31 WHERE trait_id = 4;

DELETE FROM entity_traits
 WHERE trait_id = 4
   AND entity_id IN (SELECT entity_id FROM entity_traits WHERE trait_id = 31);
UPDATE entity_traits SET trait_id = 31 WHERE trait_id = 4;

DELETE FROM entity_traits_v0
 WHERE trait_id = 4
   AND entity_id IN (SELECT entity_id FROM entity_traits_v0 WHERE trait_id = 31);
UPDATE entity_traits_v0 SET trait_id = 31 WHERE trait_id = 4;

-- ② 最大输出长度(5) -> 最大输出 Tokens(32)  【仅 category_traits】
DELETE FROM category_traits
 WHERE trait_id = 5
   AND category_id IN (SELECT category_id FROM category_traits WHERE trait_id = 32);
UPDATE category_traits SET trait_id = 32 WHERE trait_id = 5;

-- ③ 结构化JSON(9) -> 结构化输出(36)  【仅 category_traits】
DELETE FROM category_traits
 WHERE trait_id = 9
   AND category_id IN (SELECT category_id FROM category_traits WHERE trait_id = 36);
UPDATE category_traits SET trait_id = 36 WHERE trait_id = 9;

-- ④ 函数工具调用(6) -> Function_Call(34)  【仅 category_traits】
DELETE FROM category_traits
 WHERE trait_id = 6
   AND category_id IN (SELECT category_id FROM category_traits WHERE trait_id = 34);
UPDATE category_traits SET trait_id = 34 WHERE trait_id = 6;

-- ---------- 删除被合并掉的性状定义 ----------
DELETE FROM traits WHERE id IN (4, 5, 6, 9);

-- ---------- 校验 ----------
SELECT '大语言模型(28)合并后性状数' AS 说明, COUNT(*) AS 数量
FROM category_traits WHERE category_id = 28;

SELECT '被删性状定义是否残留' AS 说明, COUNT(*) AS 残留数
FROM traits WHERE id IN (4, 5, 6, 9);

SELECT '三表对 id=4 的残留引用数' AS 说明,
       (SELECT COUNT(*) FROM category_traits  WHERE trait_id = 4)
     + (SELECT COUNT(*) FROM entity_traits    WHERE trait_id = 4)
     + (SELECT COUNT(*) FROM entity_traits_v0 WHERE trait_id = 4) AS 残留引用数;

SELECT 'traits 表剩余总数' AS 说明, COUNT(*) AS 数量 FROM traits;
