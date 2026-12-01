"""实体表操作。"""
from .base import get_conn


# core/db/entities.py

def get_entity(entity_id):
    """获取单个实体（含类目关联和性状）。"""
    conn = get_conn()
    r = conn.execute(
        "SELECT id, name, description FROM entities WHERE id=?",
        (entity_id,),
    ).fetchone()
    conn.close()
    if not r:
        return None
    
    # 获取关联的类目
    conn = get_conn()
    cat_rows = conn.execute(
        "SELECT c.id, c.name FROM entity_categories ec "
        "JOIN categories c ON c.id=ec.category_id "
        "WHERE ec.entity_id=?",
        (entity_id,),
    ).fetchall()
    conn.close()
    
    categories = [{"id": c["id"], "name": c["name"]} for c in cat_rows]
    
    # 获取性状（通过实体名匹配到 official_sites）
    conn = get_conn()
    trait_rows = conn.execute(
        "SELECT et.trait_id, et.metric, t.name AS trait_name, t.description AS trait_description "
        "FROM entity_traits et "
        "JOIN official_sites os ON os.id=et.entity_id "
        "JOIN traits t ON t.id=et.trait_id "
        "WHERE os.entity=?",
        (r["name"],),
    ).fetchall()
    conn.close()
    
    traits = [{
        "trait_id": tr["trait_id"],
        "trait_name": tr["trait_name"],
        "metric": tr["metric"],
        "trait_description": tr["trait_description"] or ""
    } for tr in trait_rows]
    
    return {
        "id": r["id"],
        "name": r["name"],
        "description": r["description"] or "",
        "categories": categories,
        "traits": traits
    }


def list_entities():
    """获取所有实体（含类目关联和性状）。"""
    conn = get_conn()
    rows = conn.execute("SELECT id, name, description FROM entities ORDER BY name").fetchall()
    
    # 获取所有类目关联
    ec_rows = conn.execute(
        "SELECT ec.entity_id, c.id, c.name FROM entity_categories ec "
        "JOIN categories c ON c.id=ec.category_id"
    ).fetchall()
    
    # 获取所有性状关联（通过实体名匹配）
    trait_rows = conn.execute(
        "SELECT os.entity, et.trait_id, et.metric, t.name AS trait_name, t.description AS trait_description "
        "FROM entity_traits et "
        "JOIN official_sites os ON os.id=et.entity_id "
        "JOIN traits t ON t.id=et.trait_id"
    ).fetchall()
    
    conn.close()
    
    # 构建类目映射
    ec_map = {}
    for ec in ec_rows:
        ec_map.setdefault(ec["entity_id"], []).append(
            {"id": ec["id"], "name": ec["name"]}
        )
    
    # 构建性状映射（按实体名）
    trait_map = {}
    for tr in trait_rows:
        trait_map.setdefault(tr["entity"], []).append({
            "trait_id": tr["trait_id"],
            "trait_name": tr["trait_name"],
            "metric": tr["metric"],
            "trait_description": tr["trait_description"] or ""
        })
    
    return [
        {
            "id": r["id"],
            "name": r["name"],
            "description": r["description"] or "",
            "categories": ec_map.get(r["id"], []),
            "traits": trait_map.get(r["name"], [])
        }
        for r in rows
    ]

def create_entity(name, description="", category_ids=None):
    """创建实体。"""
    name = (name or "").strip()
    if not name:
        raise ValueError("实体名不能为空")
    
    conn = get_conn()
    try:
        # 检查是否已存在同名实体
        row = conn.execute("SELECT id FROM entities WHERE name=?", (name,)).fetchone()
        if row:
            return row["id"]
        
        # 创建实体
        cur = conn.execute(
            "INSERT INTO entities(name, description) VALUES(?,?)",
            (name, (description or "").strip()),
        )
        eid = cur.lastrowid
        
        # 添加类目关联
        if category_ids:
            for cid in category_ids:
                conn.execute(
                    "INSERT INTO entity_categories(entity_id, category_id) VALUES(?,?)",
                    (eid, cid),
                )
        
        conn.commit()
        return eid
    finally:
        conn.close()


def update_entity(entity_id, name=None, description=None, category_ids=None):
    """更新实体信息。"""
    conn = get_conn()
    try:
        if name is not None:
            name = name.strip()
            if not name:
                raise ValueError("实体名不能为空")
            conn.execute("UPDATE entities SET name=? WHERE id=?", (name, entity_id))
        
        if description is not None:
            conn.execute(
                "UPDATE entities SET description=? WHERE id=?",
                ((description or "").strip(), entity_id),
            )
        
        # 更新类目关联
        if category_ids is not None:
            conn.execute("DELETE FROM entity_categories WHERE entity_id=?", (entity_id,))
            for cid in category_ids:
                conn.execute(
                    "INSERT INTO entity_categories(entity_id, category_id) VALUES(?,?)",
                    (entity_id, cid),
                )
        
        conn.commit()
        return {"ok": True}
    finally:
        conn.close()


def delete_entity(entity_id):
    """删除实体（会级联删除关联数据）。"""
    conn = get_conn()
    conn.execute("DELETE FROM entities WHERE id=?", (entity_id,))
    conn.commit()
    conn.close()
    return {"ok": True}