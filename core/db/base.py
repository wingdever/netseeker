"""底层共享：连接、时间戳与跨业务域的实体辅助函数。

本模块不依赖任何其它 db 子模块，供所有子模块 import，避免循环依赖。
"""
import os
import sqlite3
from datetime import datetime, timezone

_DB_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DB_PATH = os.environ.get("NETSEEKER_DB", os.path.join(_DB_DIR, "netseeker.db"))


def _now():
    return datetime.now(timezone.utc).isoformat()


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


# ---------- 跨业务域的实体辅助（按名取 id / 按 id 取名 / id->名 映射） ----------
def _eid(conn, name, autocreate=False):
    """按实体名取 id；autocreate 为真且该名不存在时新建并返回 id。"""
    name = (name or "").strip()
    if not name:
        return None
    row = conn.execute("SELECT id FROM official_sites WHERE entity=?", (name,)).fetchone()
    if row:
        return row["id"]
    if autocreate:
        cur = conn.execute(
            "INSERT INTO official_sites(entity, domains, note, org, intro) VALUES(?,?,?,?,?)",
            (name, "[]", "", "", ""),
        )
        return cur.lastrowid
    return None


def _entity_name(eid):
    if not eid:
        return ""
    conn = get_conn()
    r = conn.execute("SELECT entity FROM official_sites WHERE id=?", (eid,)).fetchone()
    conn.close()
    return r["entity"] if r else ""


def _name_map(conn):
    return {r["id"]: r["entity"] for r in conn.execute("SELECT id, entity FROM official_sites")}
