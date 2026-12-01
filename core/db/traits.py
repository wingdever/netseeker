"""性状表 + 实体性状关联 + 类目性状关联。

traits：id / name / description，描述一个抽象的"性状"维度。
entity_traits：实体 ↔ 性状 的关联，并记录该实体在该性状上的参数指标 metric（string）。
例如：实体「智谱」+ 性状「上下文长度」+ metric「128K」。
"""
import sqlite3

from .base import get_conn


def create_trait(name, description=""):
    name = (name or "").strip()
    if not name:
        raise ValueError("性状名不能为空")
    conn = get_conn()
    # 幂等：同名性状已存在则直接返回其 id
    row = conn.execute("SELECT id FROM traits WHERE name=?", (name,)).fetchone()
    if row:
        conn.close()
        return row["id"]
    cur = conn.execute(
        "INSERT INTO traits(name, description) VALUES(?,?)",
        (name, (description or "").strip()),
    )
    tid = cur.lastrowid
    conn.commit()
    conn.close()
    return tid


def get_trait(tid):
    conn = get_conn()
    r = conn.execute(
        "SELECT id, name, description FROM traits WHERE id=?", (tid,)
    ).fetchone()
    conn.close()
    if not r:
        return None
    return {"id": r["id"], "name": r["name"], "description": r["description"] or ""}


def list_traits():
    conn = get_conn()
    rows = conn.execute(
        "SELECT id, name, description FROM traits ORDER BY name"
    ).fetchall()
    conn.close()
    return [
        {"id": r["id"], "name": r["name"], "description": r["description"] or ""}
        for r in rows
    ]


def update_trait(tid, name=None, description=None):
    conn = get_conn()
    if name is not None:
        name = name.strip()
        if not name:
            conn.close()
            raise ValueError("性状名不能为空")
        conn.execute("UPDATE traits SET name=? WHERE id=?", (name, tid))
    if description is not None:
        conn.execute(
            "UPDATE traits SET description=? WHERE id=?",
            ((description or "").strip(), tid),
        )
    conn.commit()
    conn.close()
    return {"ok": True}


def delete_trait(tid):
    """删除性状：先清理引用它的实体性状关联，再删性状本身。"""
    conn = get_conn()
    conn.execute("DELETE FROM entity_traits WHERE trait_id=?", (tid,))
    conn.execute("DELETE FROM category_traits WHERE trait_id=?", (tid,))
    conn.execute("DELETE FROM traits WHERE id=?", (tid,))
    conn.commit()
    conn.close()
    return {"ok": True}


# ---------- 实体性状关联（关联表） ----------
def add_entity_trait(entity_id, trait_id, metric=""):
    if not entity_id or not trait_id:
        raise ValueError("entity_id 与 trait_id 均不能为空")
    metric = (metric or "").strip()
    conn = get_conn()
    e = conn.execute("SELECT 1 FROM official_sites WHERE id=?", (entity_id,)).fetchone()
    t = conn.execute("SELECT 1 FROM traits WHERE id=?", (trait_id,)).fetchone()
    if not e or not t:
        conn.close()
        raise ValueError("entity_id 或 trait_id 不存在")
    try:
        cur = conn.execute(
            "INSERT INTO entity_traits(entity_id, trait_id, metric) VALUES(?,?,?)",
            (entity_id, trait_id, metric),
        )
    except sqlite3.IntegrityError:  # noqa: BLE001
        conn.close()
        raise ValueError("该实体已关联此性状")
    rid = cur.lastrowid
    conn.commit()
    conn.close()
    return rid


def list_entity_traits():
    conn = get_conn()
    rows = conn.execute(
        "SELECT et.id, et.entity_id, et.trait_id, et.metric, "
        "e.entity AS entity_name, t.name AS trait_name "
        "FROM entity_traits et "
        "JOIN official_sites e ON e.id=et.entity_id "
        "JOIN traits t ON t.id=et.trait_id "
        "ORDER BY et.entity_id, et.trait_id"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def update_entity_trait(rid, metric=None):
    conn = get_conn()
    if metric is not None:
        conn.execute(
            "UPDATE entity_traits SET metric=? WHERE id=?",
            ((metric or "").strip(), rid),
        )
    conn.commit()
    conn.close()
    return {"ok": True}


def delete_entity_trait(rid):
    conn = get_conn()
    conn.execute("DELETE FROM entity_traits WHERE id=?", (rid,))
    conn.commit()
    conn.close()
    return {"ok": True}


# ---------- 类目性状关联（关联表） ----------
# 每个类目可关联多种性状（多对多）。记录"某类目涵盖哪些性状维度"。
def add_category_trait(category_id, trait_id):
    if not category_id or not trait_id:
        raise ValueError("category_id 与 trait_id 均不能为空")
    conn = get_conn()
    c = conn.execute("SELECT 1 FROM categories WHERE id=?", (category_id,)).fetchone()
    t = conn.execute("SELECT 1 FROM traits WHERE id=?", (trait_id,)).fetchone()
    if not c or not t:
        conn.close()
        raise ValueError("category_id 或 trait_id 不存在")
    try:
        cur = conn.execute(
            "INSERT INTO category_traits(category_id, trait_id) VALUES(?,?)",
            (category_id, trait_id),
        )
    except sqlite3.IntegrityError:  # noqa: BLE001
        conn.close()
        raise ValueError("该类目已关联此性状")
    rid = cur.lastrowid
    conn.commit()
    conn.close()
    return rid


def list_category_traits():
    conn = get_conn()
    rows = conn.execute(
        "SELECT ct.id, ct.category_id, ct.trait_id, ct.metric_range, "
        "c.name AS category_name, t.name AS trait_name, "
        "t.description AS trait_description "
        "FROM category_traits ct "
        "JOIN categories c ON c.id=ct.category_id "
        "JOIN traits t ON t.id=ct.trait_id "
        "ORDER BY ct.category_id, ct.trait_id"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def update_category_trait(rid, metric_range=None):
    conn = get_conn()
    if metric_range is not None:
        conn.execute(
            "UPDATE category_traits SET metric_range=? WHERE id=?",
            ((metric_range or "").strip(), rid),
        )
    conn.commit()
    conn.close()
    return {"ok": True}


def delete_category_trait(rid):
    conn = get_conn()
    conn.execute("DELETE FROM category_traits WHERE id=?", (rid,))
    conn.commit()
    conn.close()
    return {"ok": True}
