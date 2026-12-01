"""符号表：id / name / description。

与 entities / categories / traits / relations 同属「字典型并列表」。
name 不强制唯一（用户明确要求），故 create 不做同名幂等去重。
"""
from .base import get_conn


def list_symbols():
    """返回 [{id, name, description}]，按 id 升序。"""
    conn = get_conn()
    rows = conn.execute(
        "SELECT id, name, description FROM symbols ORDER BY id"
    ).fetchall()
    conn.close()
    return [
        {"id": r["id"], "name": r["name"], "description": r["description"] or ""}
        for r in rows
    ]


def get_symbol(sid):
    conn = get_conn()
    r = conn.execute(
        "SELECT id, name, description FROM symbols WHERE id=?", (sid,)
    ).fetchone()
    conn.close()
    if not r:
        return None
    return {"id": r["id"], "name": r["name"], "description": r["description"] or ""}


def create_symbol(name, description=""):
    name = (name or "").strip()
    if not name:
        raise ValueError("符号名不能为空")
    conn = get_conn()
    cur = conn.execute(
        "INSERT INTO symbols(name, description) VALUES(?,?)",
        (name, (description or "").strip()),
    )
    sid = cur.lastrowid
    conn.commit()
    conn.close()
    return sid


def update_symbol(sid, name=None, description=None):
    conn = get_conn()
    if name is not None:
        name = name.strip()
        if not name:
            conn.close()
            raise ValueError("符号名不能为空")
        conn.execute("UPDATE symbols SET name=? WHERE id=?", (name, sid))
    if description is not None:
        conn.execute(
            "UPDATE symbols SET description=? WHERE id=?",
            ((description or "").strip(), sid),
        )
    conn.commit()
    conn.close()
    return {"ok": True}


def delete_symbol(sid):
    conn = get_conn()
    conn.execute("DELETE FROM symbols WHERE id=?", (sid,))
    conn.commit()
    conn.close()
    return {"ok": True}
