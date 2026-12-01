"""关系类目关联表操作。

支持关系的多类目归属。
"""
from .base import get_conn


def add_relation_category(relation_id, category_id):
    """为关系添加类目关联。"""
    if not relation_id or not category_id:
        raise ValueError("relation_id 与 category_id 均不能为空")
    
    conn = get_conn()
    try:
        cur = conn.execute(
            "INSERT INTO relation_categories(relation_id, category_id) VALUES(?,?)",
            (relation_id, category_id),
        )
        conn.commit()
        return cur.lastrowid
    except Exception as e:
        conn.close()
        raise ValueError("该关系已关联此类目")
    finally:
        conn.close()


def remove_relation_category(relation_id, category_id):
    """移除关系的某个类目关联。"""
    conn = get_conn()
    conn.execute(
        "DELETE FROM relation_categories WHERE relation_id=? AND category_id=?",
        (relation_id, category_id),
    )
    conn.commit()
    conn.close()


def get_relation_categories(relation_id):
    """获取关系关联的所有类目ID。"""
    conn = get_conn()
    rows = conn.execute(
        "SELECT category_id FROM relation_categories WHERE relation_id=?",
        (relation_id,),
    ).fetchall()
    conn.close()
    return [r["category_id"] for r in rows]


def set_relation_categories(relation_id, category_ids):
    """设置关系的类目关联（先清除旧的，再添加新的）。"""
    conn = get_conn()
    try:
        conn.execute("DELETE FROM relation_categories WHERE relation_id=?", (relation_id,))
        for cid in category_ids:
            if cid:
                conn.execute(
                    "INSERT INTO relation_categories(relation_id, category_id) VALUES(?,?)",
                    (relation_id, cid),
                )
        conn.commit()
    finally:
        conn.close()


def list_relation_categories():
    """获取所有关系类目关联（含关系名和类目名）。"""
    conn = get_conn()
    rows = conn.execute(
        "SELECT rc.id, rc.relation_id, rc.category_id, "
        "r.name AS relation_name, c.name AS category_name "
        "FROM relation_categories rc "
        "JOIN relations r ON r.id=rc.relation_id "
        "JOIN categories c ON c.id=rc.category_id "
        "ORDER BY r.name, c.name"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_relations_with_categories():
    """获取所有关系及其关联的类目列表。"""
    conn = get_conn()
    rows = conn.execute("SELECT id, name, description FROM relations ORDER BY name").fetchall()
    rc_rows = conn.execute("SELECT relation_id, category_id FROM relation_categories").fetchall()
    cat_rows = conn.execute("SELECT id, name FROM categories").fetchall()
    conn.close()
    
    cat_map = {c["id"]: c["name"] for c in cat_rows}
    rc_map = {}
    for rc in rc_rows:
        rc_map.setdefault(rc["relation_id"], []).append(rc["category_id"])
    
    return [
        {
            "id": r["id"],
            "name": r["name"],
            "description": r["description"] or "",
            "category_ids": rc_map.get(r["id"], []),
            "category_names": [cat_map.get(cid, "") for cid in rc_map.get(r["id"], [])]
        }
        for r in rows
    ]