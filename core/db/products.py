"""免费额度表 + 付费价目表。"""
import json

from .base import get_conn, _name_map, _now
from .categories import _category_name_map

def get_entity_traits(entity_id):
    """获取指定实体的所有性状及参数"""
    conn = get_conn()
    try:
        rows = conn.execute(
            """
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
                t.name
            """,
            (entity_id,)
        ).fetchall()
        
        return [
            {
                "trait_id": r["trait_id"],
                "trait_name": r["trait_name"],
                "trait_description": r["trait_description"] or "",
                "parameter": r["parameter"] or ""
            }
            for r in rows
        ]
    finally:
        conn.close()


def get_all_entities_with_traits():
    """获取所有实体及其性状参数（聚合形式）"""
    conn = get_conn()
    try:
        rows = conn.execute(
            """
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
                os.entity
            """
        ).fetchall()
        
        return [
            {
                "entity_id": r["entity_id"],
                "entity_name": r["entity_name"],
                "traits_with_params": r["traits_with_params"] or ""
            }
            for r in rows
        ]
    finally:
        conn.close()


# ---------- 免费额度表 ----------
# 记录可免费使用的产品及其免费说明，附参考链接便于核对。
def list_free_products():
    conn = get_conn()
    rows = conn.execute(
        "SELECT id, name, entity_id, free_note, url, category_id, created_at FROM free_products ORDER BY name"
    ).fetchall()
    names = _name_map(conn)
    catmap = _category_name_map(conn)
    
    # ---- 聚合实体性状（增强版）----
    eids = [r["entity_id"] for r in rows if r["entity_id"]]
    traits_map = {}  # entity_id -> [{trait_id, trait_name, trait_description, parameter}]
    
    if eids:
        ph = ",".join("?" * len(eids))
        trs = conn.execute(
            f"""
            SELECT 
                et.entity_id,
                t.id AS trait_id,
                t.name AS trait_name,
                t.description AS trait_description,
                et.metric AS parameter
            FROM entity_traits et 
            JOIN traits t ON t.id=et.trait_id 
            WHERE et.entity_id IN ({ph}) 
            AND t.name != 'api_key' AND t.name != 'base_url' 
            ORDER BY et.entity_id, t.name
            """,
            eids,
        ).fetchall()
        
        for tr in trs:
            traits_map.setdefault(tr["entity_id"], []).append({
                "trait_id": tr["trait_id"],
                "trait_name": tr["trait_name"],
                "trait_description": tr["trait_description"] or "",
                "parameter": tr["parameter"] or ""
            })
    
    conn.close()
    
    return [
        {
            "id": r["id"], 
            "name": r["name"] or "", 
            "entity_id": r["entity_id"],
            "entity": names.get(r["entity_id"], ""),
            "free_note": r["free_note"] or "",
            "url": r["url"] or "",
            "category_id": r["category_id"],
            "category_name": catmap.get(r["category_id"], ""),
            "traits": traits_map.get(r["entity_id"], []),  # 包含完整性状信息
            "created_at": r["created_at"] or ""
        }
        for r in rows
    ]


def set_free_product(fid, name, entity_id=None, free_note="", url="", category_id=None):
    name = (name or "").strip()
    if not name:
        raise ValueError("产品名不能为空")
    if not entity_id:
        raise ValueError("所属实体不能为空")
    conn = get_conn()
    if fid:
        conn.execute(
            "UPDATE free_products SET name=?, entity_id=?, free_note=?, url=?, category_id=? WHERE id=?",
            (name, entity_id, (free_note or "").strip(), (url or "").strip(), category_id, fid),
        )
    else:
        conn.execute(
            "INSERT INTO free_products(name, entity_id, free_note, url, category_id, created_at) VALUES(?,?,?,?,?,?)",
            (name, entity_id, (free_note or "").strip(), (url or "").strip(), category_id, _now()),
        )
    conn.commit()
    conn.close()


def delete_free_product(fid):
    conn = get_conn()
    conn.execute("DELETE FROM free_products WHERE id=?", (fid,))
    conn.commit()
    conn.close()


# ---------- 付费价目表 ----------
# 记录付费产品的价目档位（多行），附参考链接便于核对。
def list_paid_products():
    conn = get_conn()
    rows = conn.execute(
        "SELECT id, name, entity_id, url, prices, note, category_id, created_at FROM paid_products ORDER BY name"
    ).fetchall()
    names = _name_map(conn)
    catmap = _category_name_map(conn)
    conn.close()
    return [
        {"id": r["id"], "name": r["name"] or "", "entity_id": r["entity_id"],
         "entity": names.get(r["entity_id"], ""), "url": r["url"] or "",
         "prices": json.loads(r["prices"] or "[]"), "note": r["note"] or "",
         "category_id": r["category_id"], "category_name": catmap.get(r["category_id"], ""),
         "created_at": r["created_at"] or ""}
        for r in rows
    ]


def set_paid_product(pid, name, entity_id=None, url="", prices=None, note=""):
    name = (name or "").strip()
    if not name:
        raise ValueError("产品名不能为空")
    if not entity_id:
        raise ValueError("所属实体不能为空")
    prices = prices or []
    clean = []
    for p in prices:
        label = (p.get("label") or "").strip()
        price = (p.get("price") or "").strip()
        if not (label or price):
            continue
        clean.append({"label": label, "price": price,
                      "note": (p.get("note") or "").strip()})
    conn = get_conn()
    if pid:
        conn.execute(
            "UPDATE paid_products SET name=?, entity_id=?, url=?, prices=?, note=? WHERE id=?",
            (name, entity_id, (url or "").strip(),
             json.dumps(clean, ensure_ascii=False), (note or "").strip(), pid),
        )
    else:
        conn.execute(
            "INSERT INTO paid_products(name, entity_id, url, prices, note, created_at) VALUES(?,?,?,?,?,?)",
            (name, entity_id, (url or "").strip(),
             json.dumps(clean, ensure_ascii=False), (note or "").strip(), _now()),
        )
    conn.commit()
    conn.close()


def delete_paid_product(pid):
    conn = get_conn()
    conn.execute("DELETE FROM paid_products WHERE id=?", (pid,))
    conn.commit()
    conn.close()
