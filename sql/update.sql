
# 获取单个实体的所有性状及参数
SELECT 
    t.id AS trait_id,
    t.name AS trait_name,
    t.description AS trait_description,
    et.metric AS parameter
FROM 
    entity_traits et
JOIN 
    traits t ON et.trait_id = t.id
WHERE 
    et.entity_id = ?
ORDER BY 
    t.name;

# 获取所有实体的所有性状及参数
SELECT 
    os.entity AS entity_name,
    os.id AS entity_id,
    GROUP_CONCAT(t.name || ': ' || COALESCE(et.metric, ''), '; ') AS traits_with_params
FROM 
    official_sites os
LEFT JOIN 
    entity_traits et ON os.id = et.entity_id
LEFT JOIN 
    traits t ON et.trait_id = t.id
GROUP BY 
    os.id, os.entity
ORDER BY 
    os.entity;

    