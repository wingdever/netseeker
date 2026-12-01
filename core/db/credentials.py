"""凭证表（credentials）：按域名存取 cookies / headers。"""
import json

from .base import get_conn, _now


def get_credential(domain):
    conn = get_conn()
    row = conn.execute(
        "SELECT cookies, headers FROM credentials WHERE domain=?", (domain,)
    ).fetchone()
    conn.close()
    if row:
        return json.loads(row["cookies"] or "{}"), json.loads(row["headers"] or "{}")
    return {}, {}


def set_credential(domain, cookies, headers, note=""):
    conn = get_conn()
    conn.execute(
        """INSERT INTO credentials(domain, cookies, headers, note, updated_at)
           VALUES(?,?,?,?,?)
           ON CONFLICT(domain) DO UPDATE SET
             cookies=excluded.cookies, headers=excluded.headers,
             note=excluded.note, updated_at=excluded.updated_at""",
        (domain, json.dumps(cookies), json.dumps(headers), note, _now()),
    )
    conn.commit()
    conn.close()


def delete_credential(domain):
    conn = get_conn()
    conn.execute("DELETE FROM credentials WHERE domain=?", (domain,))
    conn.commit()
    conn.close()


def list_credentials():
    conn = get_conn()
    rows = conn.execute(
        "SELECT domain, note, updated_at FROM credentials ORDER BY domain"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]
