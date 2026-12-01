"""官网登记表：实体主表 + 子产品/项目 + 待确认队列（统一 entity_id）。

资本实体 official_sites 是主表（带 id），子产品 / 免费 / 付费 / 待确认 / 别名
统一用 entity_id 引用它。改名只动主表一行，引用自动跟随。
"""
import json

from .base import get_conn, _name_map, _entity_name, _now
from .categories import _category_name_map


def list_official_sites():
    conn = get_conn()
    rows = conn.execute(
        "SELECT id, entity, domains, note, org, intro, category_id FROM official_sites ORDER BY entity"
    ).fetchall()
    subs = conn.execute(
        "SELECT id, entity_id, name, url, kind, intro FROM official_subdomains ORDER BY entity_id, id"
    ).fetchall()
    catmap = _category_name_map(conn)
    conn.close()
    by_eid = {}
    for s in subs:
        by_eid.setdefault(s["entity_id"], []).append(
            {"id": s["id"], "entity_id": s["entity_id"], "name": s["name"],
             "url": s["url"] or "", "kind": s["kind"] or "产品", "intro": s["intro"] or ""}
        )
    out = []
    for r in rows:
        cid = r["category_id"]
        out.append({
            "id": r["id"], "entity": r["entity"],
            "domains": json.loads(r["domains"] or "[]"),
            "note": r["note"] or "", "org": r["org"] or "", "intro": r["intro"] or "",
            "category_id": cid, "category_name": catmap.get(cid, ""),
            "subs": by_eid.get(r["id"], []),
        })
    return out


def set_official_site(entity, domains, note="", org="", intro=""):
    conn = get_conn()
    cur = conn.execute(
        """INSERT INTO official_sites(entity, domains, note, org, intro) VALUES(?,?,?,?,?)
           ON CONFLICT(entity) DO UPDATE SET
             domains=excluded.domains, note=excluded.note,
             org=excluded.org, intro=excluded.intro""",
        (entity, json.dumps(list(domains)), note, org, intro),
    )
    eid = cur.lastrowid
    if not eid:
        row = conn.execute("SELECT id FROM official_sites WHERE entity=?", (entity,)).fetchone()
        eid = row["id"] if row else None
    conn.commit()
    conn.close()
    return eid


def delete_official_site(entity_id):
    conn = get_conn()
    conn.execute("DELETE FROM official_sites WHERE id=?", (entity_id,))
    conn.execute("DELETE FROM official_subdomains WHERE entity_id=?", (entity_id,))
    conn.execute("DELETE FROM free_products WHERE entity_id=?", (entity_id,))
    conn.execute("DELETE FROM paid_products WHERE entity_id=?", (entity_id,))
    conn.execute("DELETE FROM official_pending WHERE entity_id=?", (entity_id,))
    conn.execute("DELETE FROM entity_aliases WHERE entity_id=?", (entity_id,))
    conn.execute("DELETE FROM entity_traits WHERE entity_id=?", (entity_id,))
    conn.execute("DELETE FROM apikeys WHERE provider_id=?", (entity_id,))
    conn.commit()
    conn.close()


# ---------- official sub-products / projects ----------
def list_official_subdomains(entity_id=None):
    conn = get_conn()
    if entity_id:
        rows = conn.execute(
            "SELECT id, entity_id, name, url, kind, intro FROM official_subdomains WHERE entity_id=? ORDER BY id",
            (entity_id,),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT id, entity_id, name, url, kind, intro FROM official_subdomains ORDER BY entity_id, id"
        ).fetchall()
    names = _name_map(conn)
    conn.close()
    return [
        {"id": r["id"], "entity_id": r["entity_id"], "entity": names.get(r["entity_id"], ""),
         "name": r["name"], "url": r["url"] or "",
         "kind": r["kind"] or "产品", "intro": r["intro"] or ""}
        for r in rows
    ]


def set_official_subdomain(entity_id, name, url="", kind="产品", intro=""):
    if not entity_id:
        raise ValueError("entity_id 不能为空")
    name = (name or "").strip()
    if not name:
        raise ValueError("name 不能为空")
    conn = get_conn()
    conn.execute(
        "INSERT INTO official_subdomains(entity_id, name, url, kind, intro) VALUES(?,?,?,?,?)",
        (entity_id, name, url.strip(), kind.strip() or "产品", intro.strip()),
    )
    conn.commit()
    conn.close()


def delete_official_subdomain(sub_id):
    conn = get_conn()
    conn.execute("DELETE FROM official_subdomains WHERE id=?", (sub_id,))
    conn.commit()
    conn.close()


# ---------- pending queue (AI 搜索补充 -> 用户逐个确认) ----------
# 官网登记表的主更新路径：AI 搜索到候选 -> 落入待确认队列 -> 用户在 UI 上
# 逐条「确认」（合并进正式表）或「驳回」（丢弃）。手动录入仅作兜底。
def list_pending():
    conn = get_conn()
    rows = conn.execute(
        "SELECT * FROM official_pending ORDER BY id DESC"
    ).fetchall()
    names = _name_map(conn)
    conn.close()
    out = []
    for r in rows:
        out.append({
            "id": r["id"], "ptype": r["ptype"] or "site",
            "entity_id": r["entity_id"], "entity": names.get(r["entity_id"], ""),
            "domains": json.loads(r["domains"] or "[]"),
            "note": r["note"] or "", "org": r["org"] or "", "intro": r["intro"] or "",
            "name": r["name"] or "", "url": r["url"] or "", "kind": r["kind"] or "产品",
            "source": r["source"] or "", "created_at": r["created_at"] or "",
        })
    return out


def add_pending(ptype="site", entity_id=None, domains=None, note="", org="", intro="",
                name="", url="", kind="产品", source=""):
    """录入一条待确认提案。返回 (pending_id, skipped_reason)。
    去重：同类型、同实体、同关键内容的提案不重复录入；已在正式表里的也不再提案。
    """
    if not entity_id:
        raise ValueError("entity_id 不能为空")
    ptype = (ptype or "site").strip()
    domains = [d.strip().lower() for d in (domains or []) if d and d.strip()]

    conn = get_conn()
    if ptype == "sub":
        name = (name or "").strip()
        if not name:
            conn.close()
            raise ValueError("子产品提案 name 不能为空")
        # 已在正式子产品表里？
        dup = conn.execute(
            "SELECT 1 FROM official_subdomains WHERE entity_id=? AND name=?", (entity_id, name)
        ).fetchone()
        if dup:
            conn.close()
            return None, "已在正式登记表中"
        # 已在待确认队列里？
        dup = conn.execute(
            "SELECT 1 FROM official_pending WHERE ptype='sub' AND entity_id=? AND name=?",
            (entity_id, name),
        ).fetchone()
        if dup:
            conn.close()
            return None, "已在待确认队列中"
    else:  # site
        # 若该实体已存在且提案域名全部已登记，则跳过
        row = conn.execute(
            "SELECT domains FROM official_sites WHERE id=?", (entity_id,)
        ).fetchone()
        if row is not None:
            have = set(json.loads(row["domains"] or "[]"))
            if domains and set(domains).issubset(have):
                conn.close()
                return None, "该实体域名已全部登记"
        dup = conn.execute(
            "SELECT 1 FROM official_pending WHERE ptype='site' AND entity_id=?", (entity_id,)
        ).fetchone()
        if dup:
            conn.close()
            return None, "已在待确认队列中"

    cur = conn.execute(
        """INSERT INTO official_pending
           (ptype, entity_id, domains, note, org, intro, name, url, kind, source, created_at)
           VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
        (ptype, entity_id, json.dumps(domains), note, org, intro,
         name.strip() if name else "", (url or "").strip(),
         (kind or "产品").strip() or "产品", source, _now()),
    )
    pid = cur.lastrowid
    conn.commit()
    conn.close()
    return pid, None


def approve_pending(pid):
    """确认一条提案：合并进正式表，然后从队列删除。返回结果 dict。"""
    conn = get_conn()
    r = conn.execute("SELECT * FROM official_pending WHERE id=?", (pid,)).fetchone()
    if not r:
        conn.close()
        return {"ok": False, "error": "提案不存在"}
    ptype = r["ptype"] or "site"
    entity_id = r["entity_id"]
    entity_name = _entity_name(entity_id)

    if ptype == "sub":
        name = (r["name"] or "").strip()
        exists = conn.execute(
            "SELECT 1 FROM official_subdomains WHERE entity_id=? AND name=?", (entity_id, name)
        ).fetchone()
        if not exists:
            conn.execute(
                "INSERT INTO official_subdomains(entity_id, name, url, kind, intro) VALUES(?,?,?,?,?)",
                (entity_id, name, (r["url"] or "").strip(),
                 (r["kind"] or "产品").strip() or "产品", (r["intro"] or "").strip()),
            )
        result = {"ok": True, "ptype": "sub", "entity_id": entity_id, "entity": entity_name, "name": name}
    else:  # site：新实体则插入；已存在则并入域名、回填空字段
        new_domains = json.loads(r["domains"] or "[]")
        row = conn.execute(
            "SELECT domains, note, org, intro FROM official_sites WHERE id=?", (entity_id,)
        ).fetchone()
        if row is None:
            conn.execute(
                "INSERT INTO official_sites(entity, domains, note, org, intro) VALUES(?,?,?,?,?)",
                (entity_name, json.dumps(new_domains), r["note"] or "", r["org"] or "", r["intro"] or ""),
            )
        else:
            merged, seen = [], set()
            for d in json.loads(row["domains"] or "[]") + new_domains:
                if d and d not in seen:
                    seen.add(d)
                    merged.append(d)
            conn.execute(
                """UPDATE official_sites SET domains=?,
                   note=CASE WHEN COALESCE(note,'')='' THEN ? ELSE note END,
                   org=CASE WHEN COALESCE(org,'')='' THEN ? ELSE org END,
                   intro=CASE WHEN COALESCE(intro,'')='' THEN ? ELSE intro END
                   WHERE id=?""",
                (json.dumps(merged), r["note"] or "", r["org"] or "", r["intro"] or "", entity_id),
            )
        result = {"ok": True, "ptype": "site", "entity_id": entity_id, "entity": entity_name}

    conn.execute("DELETE FROM official_pending WHERE id=?", (pid,))
    conn.commit()
    conn.close()
    return result


def reject_pending(pid):
    conn = get_conn()
    conn.execute("DELETE FROM official_pending WHERE id=?", (pid,))
    conn.commit()
    conn.close()
    return {"ok": True}


def count_pending():
    conn = get_conn()
    n = conn.execute("SELECT COUNT(*) AS c FROM official_pending").fetchone()["c"]
    conn.close()
    return n
