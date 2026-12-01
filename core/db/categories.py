"""产品类目表 + 类目继承关系 + 绑定（实体 / 免费 / 付费）。

categories：id / name / description。
category_relations：类目之间的继承等关系（关联表）。
  parent_id = 更宽泛（上级）类目；child_id = 更细分（下级）类目；
  relation_type='inherit' 表示 child 继承 parent。
实体主表 official_sites 与产品表 free/paid_products 通过可空的
category_id 引用 categories.id（两者都要：实体有类目，产品也能细分到子类目）。
"""
import sqlite3

from .base import get_conn


def _category_name_map(conn):
    return {r["id"]: r["name"] for r in conn.execute("SELECT id, name FROM categories")}


def _category_ancestors(conn, cid, _seen=None):
    """返回 cid 的所有祖先类目 id 集合（沿 parent_id 向上）。用于循环检测。"""
    if _seen is None:
        _seen = set()
    rows = conn.execute(
        "SELECT parent_id FROM category_relations WHERE child_id=?", (cid,)
    ).fetchall()
    for r in rows:
        p = r["parent_id"]
        if p in _seen:
            continue
        _seen.add(p)
        _category_ancestors(conn, p, _seen)
    return _seen

# 取类目的直接性状
def _category_traits_map(conn):
    """返回 {category_id: [{trait_id, trait_name, metric_range}]}，仅直接关联（不含继承）。
    metric_range 列若因 ALTER 未执行而不存在，则安全降级为 ''。"""
    has_range = conn.execute(
        "SELECT 1 FROM pragma_table_info('category_traits') WHERE name='metric_range'"
    ).fetchone()
    if has_range:
        rows = conn.execute(
            "SELECT ct.category_id AS category_id, ct.trait_id AS trait_id, "
            "t.name AS trait_name, ct.metric_range AS metric_range "
            "FROM category_traits ct JOIN traits t ON t.id=ct.trait_id "
            "ORDER BY ct.trait_id"
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT ct.category_id AS category_id, ct.trait_id AS trait_id, "
            "t.name AS trait_name, '' AS metric_range "
            "FROM category_traits ct JOIN traits t ON t.id=ct.trait_id "
            "ORDER BY ct.trait_id"
        ).fetchall()
    out = {}
    for r in rows:
        out.setdefault(r["category_id"], []).append({
            "trait_id": r["trait_id"],
            "trait_name": r["trait_name"],
            "metric_range": r["metric_range"] or "",
        })
    return out


def create_category(name, description=""):
    name = (name or "").strip()
    if not name:
        raise ValueError("类目名不能为空")
    conn = get_conn()
    # 幂等：同名类目已存在则直接返回其 id
    row = conn.execute("SELECT id FROM categories WHERE name=?", (name,)).fetchone()
    if row:
        conn.close()
        return row["id"]
    cur = conn.execute(
        "INSERT INTO categories(name, description) VALUES(?,?)",
        (name, (description or "").strip()),
    )
    cid = cur.lastrowid
    conn.commit()
    conn.close()
    return cid


def get_category(cid):
    conn = get_conn()
    r = conn.execute(
        "SELECT id, name, description FROM categories WHERE id=?", (cid,)
    ).fetchone()
    conn.close()
    if not r:
        return None
    return {"id": r["id"], "name": r["name"], "description": r["description"] or ""}


def list_categories():
    """[{id, name, description, parent_ids, child_ids, traits}] —— 含继承关系两端 id 与直接关联性状。"""
    conn = get_conn()
    rows = conn.execute(
        "SELECT id, name, description FROM categories ORDER BY name"
    ).fetchall()
    rels = conn.execute(
        "SELECT parent_id, child_id, relation_type FROM category_relations"
    ).fetchall()
    traits_map = _category_traits_map(conn)
    conn.close()
    parents, children = {}, {}
    for rr in rels:
        if rr["relation_type"] == "inherit":
            parents.setdefault(rr["child_id"], []).append(rr["parent_id"])
            children.setdefault(rr["parent_id"], []).append(rr["child_id"])
    out = []
    for r in rows:
        cid = r["id"]
        out.append({
            "id": cid, "name": r["name"], "description": r["description"] or "",
            "parent_ids": parents.get(cid, []), "child_ids": children.get(cid, []),
            "traits": traits_map.get(cid, []),
        })
    return out



def update_category(cid, name=None, description=None):
    conn = get_conn()
    if name is not None:
        name = name.strip()
        if not name:
            conn.close()
            raise ValueError("类目名不能为空")
        conn.execute("UPDATE categories SET name=? WHERE id=?", (name, cid))
    if description is not None:
        conn.execute(
            "UPDATE categories SET description=? WHERE id=?",
            ((description or "").strip(), cid),
        )
    conn.commit()
    conn.close()
    return {"ok": True}


def delete_category(cid):
    """删除类目：解除实体/产品的引用（置空），删除相关继承边，再删类目本身。"""
    conn = get_conn()
    conn.execute("UPDATE official_sites SET category_id=NULL WHERE category_id=?", (cid,))
    conn.execute("UPDATE free_products SET category_id=NULL WHERE category_id=?", (cid,))
    conn.execute("UPDATE paid_products SET category_id=NULL WHERE category_id=?", (cid,))
    conn.execute(
        "DELETE FROM category_relations WHERE parent_id=? OR child_id=?", (cid, cid)
    )
    conn.execute("DELETE FROM category_traits WHERE category_id=?", (cid,))
    conn.execute("DELETE FROM categories WHERE id=?", (cid,))
    conn.commit()
    conn.close()
    return {"ok": True}


# ---------- 类目继承关系（关联表） ----------
def add_category_relation(parent_id, child_id, relation_type="inherit"):
    if not parent_id or not child_id:
        raise ValueError("parent_id 与 child_id 均不能为空")
    relation_type = (relation_type or "inherit").strip() or "inherit"
    if parent_id == child_id:
        raise ValueError("类目不能继承自身")
    conn = get_conn()
    p = conn.execute("SELECT 1 FROM categories WHERE id=?", (parent_id,)).fetchone()
    c = conn.execute("SELECT 1 FROM categories WHERE id=?", (child_id,)).fetchone()
    if not p or not c:
        conn.close()
        raise ValueError("parent_id 或 child_id 不存在")
    # 循环检测：若 child 已是 parent 的祖先（沿 parent_id 向上能回到 child），
    # 则让 parent 成为 child 的父级会闭合成环。
    anc = _category_ancestors(conn, parent_id)
    if child_id in anc:
        conn.close()
        raise ValueError("会形成循环继承")
    try:
        cur = conn.execute(
            "INSERT INTO category_relations(parent_id, child_id, relation_type) VALUES(?,?,?)",
            (parent_id, child_id, relation_type),
        )
    except sqlite3.IntegrityError:  # noqa: BLE001
        conn.close()
        raise ValueError("该继承关系已存在")
    rid = cur.lastrowid
    conn.commit()
    conn.close()
    return rid


def list_category_relations():
    conn = get_conn()
    rows = conn.execute(
        "SELECT r.id, r.parent_id, r.child_id, r.relation_type, "
        "p.name AS parent_name, c.name AS child_name "
        "FROM category_relations r "
        "JOIN categories p ON p.id=r.parent_id "
        "JOIN categories c ON c.id=r.child_id "
        "ORDER BY r.parent_id, r.child_id"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def delete_category_relation(rid):
    conn = get_conn()
    conn.execute("DELETE FROM category_relations WHERE id=?", (rid,))
    conn.commit()
    conn.close()
    return {"ok": True}


# ---------- 绑定类目（实体 / 免费产品 / 付费产品） ----------
def set_entity_category(eid, category_id):
    conn = get_conn()
    if category_id is not None:
        ok = conn.execute("SELECT 1 FROM categories WHERE id=?", (category_id,)).fetchone()
        if not ok:
            conn.close()
            raise ValueError("类目不存在")
    conn.execute(
        "UPDATE official_sites SET category_id=? WHERE id=?", (category_id, eid)
    )
    conn.commit()
    conn.close()
    return {"ok": True}


def set_free_category(fid, category_id):
    conn = get_conn()
    if category_id is not None:
        ok = conn.execute("SELECT 1 FROM categories WHERE id=?", (category_id,)).fetchone()
        if not ok:
            conn.close()
            raise ValueError("类目不存在")
    conn.execute(
        "UPDATE free_products SET category_id=? WHERE id=?", (category_id, fid)
    )
    conn.commit()
    conn.close()
    return {"ok": True}


def set_paid_category(pid, category_id):
    conn = get_conn()
    if category_id is not None:
        ok = conn.execute("SELECT 1 FROM categories WHERE id=?", (category_id,)).fetchone()
        if not ok:
            conn.close()
            raise ValueError("类目不存在")
    conn.execute(
        "UPDATE paid_products SET category_id=? WHERE id=?", (category_id, pid)
    )
    conn.commit()
    conn.close()
    return {"ok": True}
