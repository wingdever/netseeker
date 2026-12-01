"""任务 / 来源 / 说法（jobs / sources / claims）。"""
import json

from .base import get_conn, _now


def create_job(topic, num_sources):
    conn = get_conn()
    c = conn.cursor()
    c.execute(
        "INSERT INTO jobs(topic, status, num_sources, created_at) VALUES(?,?,?,?)",
        (topic, "pending", num_sources, _now()),
    )
    jid = c.lastrowid
    conn.commit()
    conn.close()
    return jid


def update_job(jid, **fields):
    if not fields:
        return
    conn = get_conn()
    sets = ", ".join(f"{k}=?" for k in fields)
    conn.execute(f"UPDATE jobs SET {sets} WHERE id=?", list(fields.values()) + [jid])
    conn.commit()
    conn.close()


def insert_source(jid, url, domain, title, status, kind="thirdparty",
                  sentence_count=0, error=None):
    conn = get_conn()
    conn.execute(
        """INSERT INTO sources(job_id, url, domain, title, status, kind, sentence_count, error)
           VALUES(?,?,?,?,?,?,?,?)""",
        (jid, url, domain, title, status, kind, sentence_count, error),
    )
    conn.commit()
    conn.close()


def insert_claims(jid, claims):
    conn = get_conn()
    for cl in claims:
        conn.execute(
            """INSERT INTO claims(job_id, text, support_count, credibility,
               official_confirmed, official_domains, domains, relevance, relevant)
               VALUES(?,?,?,?,?,?,?,?,?)""",
            (jid, cl["text"], cl["support_count"], cl["credibility"],
             int(bool(cl.get("official_confirmed"))),
             json.dumps(cl.get("official_domains", []), ensure_ascii=False),
             json.dumps(cl.get("domains", []), ensure_ascii=False),
             cl.get("relevance"),
             int(bool(cl.get("relevant")))),
        )
    conn.commit()
    conn.close()


def get_job(jid):
    conn = get_conn()
    job = conn.execute("SELECT * FROM jobs WHERE id=?", (jid,)).fetchone()
    if not job:
        conn.close()
        return None
    sources = conn.execute(
        "SELECT * FROM sources WHERE job_id=? ORDER BY kind, id", (jid,)
    ).fetchall()
    claims = conn.execute(
        "SELECT * FROM claims WHERE job_id=? ORDER BY official_confirmed DESC, support_count DESC, credibility DESC",
        (jid,),
    ).fetchall()
    conn.close()
    return {
        "job": dict(job),
        "sources": [dict(s) for s in sources],
        "claims": [dict(c) for c in claims],
    }


def list_jobs():
    conn = get_conn()
    rows = conn.execute(
        "SELECT id, topic, status, overall_score, num_sources, created_at FROM jobs ORDER BY id DESC LIMIT 50"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]
