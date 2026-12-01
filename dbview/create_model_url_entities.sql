-- ============================================================
-- 为模型实体创建「官方文档地址」URL 实体，关联 url 类目(105)，
-- 并建立 entity_relations: url --as_site(2)--> 模型实体
--
-- 用法: sqlite3 netseeker.db < create_model_url_entities.sql
-- 幂等: 可重复执行，不报错、不重复建数据
--
-- 方向说明: as_site = "url作为对应事物的互联网站点"
--          故 entity_id = url实体, to_entity_id = 模型实体
--          (与 "url as_site xxx_api" 一致)
-- ============================================================

-- 源数据: (model_entity_id, official_url)
DROP TABLE IF EXISTS _src;
CREATE TEMP TABLE _src (
  model_entity_id INTEGER,
  url TEXT
);

INSERT INTO _src(model_entity_id, url) VALUES
  (166, 'https://docs.bigmodel.cn/cn/guide/models/free/cogvideox-flash'),            -- CogVideoX-Flash
  (165, 'https://docs.bigmodel.cn/cn/guide/models/free/cogview-3-flash'),            -- Cogview-3-Flash
  (151, 'https://deepseek-ocr.org/zh'),                                              -- DeepSeek-OCR (SiliconFlow)
  (176, 'https://deepseek-ocr.org/zh'),                                              -- DeepSeek-OCR (xfyun) 同一地址 -> 1 个 url 实体，关联两个模型实体
  (152, 'https://www.modelscope.cn/models/deepseek-ai/DeepSeek-R1-0528-Qwen3-8B'),   -- DeepSeek-R1-0528-Qwen3-8B
  (146, 'https://docs.bigmodel.cn/cn/guide/models/free/glm-4-flash-250414'),        -- GLM-4-Flash-250414
  (148, 'https://docs.bigmodel.cn/cn/guide/models/free/glm-4.1v-thinking-flash'),   -- GLM-4.1V-Thinking-Flash
  (145, 'https://docs.bigmodel.cn/cn/guide/models/free/glm-4.5-flash'),             -- GLM-4.5-Flash
  (147, 'https://docs.bigmodel.cn/cn/guide/models/free/glm-4.6v-flash'),            -- GLM-4.6V-Flash
  (144, 'https://docs.bigmodel.cn/cn/guide/models/free/glm-4.7-flash'),             -- GLM-4.7-Flash
  (149, 'https://docs.bigmodel.cn/cn/guide/models/free/glm-4v-flash'),             -- GLM-4V-Flash
  (150, 'https://github.com/zai-org/GLM-4');                                        -- GLM-Z1-9B-0414

-- 1) 创建 URL 实体（按 url 去重，已存在则跳过）
INSERT INTO entities(name, description)
SELECT DISTINCT s.url, '官方文档地址'
FROM _src s
WHERE NOT EXISTS (SELECT 1 FROM entities e WHERE e.name = s.url);

-- 2) URL 实体 -> url 类目(105)
INSERT INTO entity_categories(entity_id, category_id)
SELECT DISTINCT e.id, 105
FROM _src s
JOIN entities e ON e.name = s.url
WHERE NOT EXISTS (
  SELECT 1 FROM entity_categories ec
  WHERE ec.entity_id = e.id AND ec.category_id = 105
);

-- 3) entity_relations: url --as_site(2)--> 模型实体
--    （DeepSeek-OCR 会生成两条: 151 与 176）
INSERT INTO entity_relations(entity_id, relationship_id, to_entity_id)
SELECT e.id, 2, s.model_entity_id
FROM _src s
JOIN entities e ON e.name = s.url
WHERE NOT EXISTS (
  SELECT 1 FROM entity_relations er
  WHERE er.entity_id = e.id
    AND er.relationship_id = 2
    AND er.to_entity_id = s.model_entity_id
);

-- ---------- 校验 ----------
SELECT 'URL实体(官方文档地址)' AS 说明, COUNT(*) AS 数量
FROM entities WHERE description = '官方文档地址';

SELECT e.id AS url实体id, e.name AS 官方地址, '已关联 url类目(105)' AS 状态
FROM entities e
JOIN entity_categories ec ON ec.entity_id = e.id
WHERE ec.category_id = 105 AND e.description = '官方文档地址';

SELECT e.name AS url实体, m.name AS 目标模型实体, r.id AS 关系行id
FROM entity_relations r
JOIN entities e ON e.id = r.entity_id
JOIN entities m ON m.id = r.to_entity_id
WHERE r.relationship_id = 2 AND e.description = '官方文档地址'
ORDER BY m.name;

DROP TABLE IF EXISTS _src;
