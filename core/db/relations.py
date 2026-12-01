"""关系表 + 实体关联表。

relations：id / name / description，描述实体之间的关系类型。
entity_relations：实体 ↔ 关系 ↔ 实体 的关联。
"""
import sqlite3

from .base import get_conn
from .relation_categories import get_relation_categories


def create_relation(name, description="", category_ids=None):
    name = (name or "").strip()
    if not name:
        raise ValueError("关系名不能为空")
    conn = get_conn()
    row = conn.execute("SELECT id FROM relations WHERE name=?", (name,)).fetchone()
    if row:
        conn.close()
        return row["id"]
    
    cur = conn.execute(
        "INSERT INTO relations(name, description) VALUES(?,?)",
        (name, (description or "").strip()),
    )
    rid = cur.lastrowid
    
    # 添加类目关联
    if category_ids:
        for cid in category_ids:
            conn.execute(
                "INSERT INTO relation_categories(relation_id, category_id) VALUES(?,?)",
                (rid, cid),
            )
    
    conn.commit()
    conn.close()
    return rid


def get_relation(rid):
    conn = get_conn()
    r = conn.execute(
        "SELECT id, name, description FROM relations WHERE id=?", (rid,)
    ).fetchone()
    conn.close()
    if not r:
        return None
    
    category_ids = get_relation_categories(rid)
    
    return {
        "id": r["id"], 
        "name": r["name"], 
        "description": r["description"] or "",
        "category_ids": category_ids
    }


def list_relations():
    conn = get_conn()
    rows = conn.execute(
        "SELECT id, name, description FROM relations ORDER BY name"
    ).fetchall()
    conn.close()
    
    return [
        {
            "id": r["id"], 
            "name": r["name"], 
            "description": r["description"] or "",
            "category_ids": get_relation_categories(r["id"])
        }
        for r in rows
    ]


def update_relation(rid, name=None, description=None, category_ids=None):
    conn = get_conn()
    if name is not None:
        name = name.strip()
        if not name:
            conn.close()
            raise ValueError("关系名不能为空")
        conn.execute("UPDATE relations SET name=? WHERE id=?", (name, rid))
    if description is not None:
        conn.execute(
            "UPDATE relations SET description=? WHERE id=?",
            ((description or "").strip(), rid),
        )
    
    # 更新类目关联
    if category_ids is not None:
        conn.execute("DELETE FROM relation_categories WHERE relation_id=?", (rid,))
        for cid in category_ids:
            conn.execute(
                "INSERT INTO relation_categories(relation_id, category_id) VALUES(?,?)",
                (rid, cid),
            )
    
    conn.commit()
    conn.close()
    return {"ok": True}


def delete_relation(rid):
    """删除关系：先清理引用它的实体关联和类目关联，再删关系本身。"""
    conn = get_conn()
    conn.execute("DELETE FROM entity_relations WHERE relationship_id=?", (rid,))
    conn.execute("DELETE FROM relation_categories WHERE relation_id=?", (rid,))
    conn.execute("DELETE FROM relations WHERE id=?", (rid,))
    conn.commit()
    conn.close()
    return {"ok": True}


# ---------- 实体关联表（entity_relations） ----------
def add_entity_relation(entity_id, relationship_id, to_entity_id):
    if not entity_id or not relationship_id or not to_entity_id:
        raise ValueError("entity_id、relationship_id、to_entity_id 均不能为空")
    conn = get_conn()
    e1 = conn.execute("SELECT 1 FROM entities WHERE id=?", (entity_id,)).fetchone()
    e2 = conn.execute("SELECT 1 FROM entities WHERE id=?", (to_entity_id,)).fetchone()
    r = conn.execute("SELECT 1 FROM relations WHERE id=?", (relationship_id,)).fetchone()
    if not e1 or not e2 or not r:
        conn.close()
        raise ValueError("entity_id、to_entity_id 或 relationship_id 不存在")
    try:
        cur = conn.execute(
            "INSERT INTO entity_relations(entity_id, relationship_id, to_entity_id) VALUES(?,?,?)",
            (entity_id, relationship_id, to_entity_id),
        )
    except sqlite3.IntegrityError:  # noqa: BLE001
        conn.close()
        raise ValueError("该实体关系已存在")
    rid = cur.lastrowid
    conn.commit()
    conn.close()
    return rid


def list_entity_relations():
    conn = get_conn()
    rows = conn.execute(
        "SELECT er.id, er.entity_id, er.relationship_id, er.to_entity_id, "
        "e1.name AS entity_name, r.name AS relationship_name, e2.name AS to_entity_name "
        "FROM entity_relations er "
        "JOIN entities e1 ON e1.id=er.entity_id "
        "JOIN relations r ON r.id=er.relationship_id "
        "JOIN entities e2 ON e2.id=er.to_entity_id "
        "ORDER BY er.entity_id, er.relationship_id"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def update_entity_relation(rid, relationship_id=None, to_entity_id=None):
    conn = get_conn()
    if relationship_id is not None:
        conn.execute(
            "UPDATE entity_relations SET relationship_id=? WHERE id=?",
            (relationship_id, rid),
        )
    if to_entity_id is not None:
        conn.execute(
            "UPDATE entity_relations SET to_entity_id=? WHERE id=?",
            (to_entity_id, rid),
        )
    conn.commit()
    conn.close()
    return {"ok": True}


def delete_entity_relation(rid):
    conn = get_conn()
    conn.execute("DELETE FROM entity_relations WHERE id=?", (rid,))
    conn.commit()
    conn.close()
    return {"ok": True}