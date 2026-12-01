"""文档库：抓取语料落库为文档，并与结构化实体 / 类目关联。

一篇「文档」对应任务管线抓到的一个网页来源：
- content  = 抽取后的正文句子（落库，便于日后检索 / 重摘要）
- summary  = 抽取式或 LLM 摘要（由 core.summarize 生成）
- entity_id / category_id = 关联到 official_sites 实体与 categories 类目
"""
from .base import get_conn, _now


def create_document(job_id, topic, url, domain, title, kind, content,
                    summary, entity_id=None, category_id=None):
    conn = get_conn()
    c = conn.cursor()
    c.execute(
        """INSERT INTO documents
           (job_id, topic, url, domain, title, kind, content, summary,
            entity_id, category_id, created_at)
           VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
        (job_id, topic, url, domain, title, kind, content, summary,
         entity_id, category_id, _now()),
    )
    did = c.lastrowid
    conn.commit()
    conn.close()
    return did


def list_documents(entity_id=None, limit=100, offset=0):
    conn = get_conn()
    sql = ("SELECT id, job_id, topic, url, domain, title, kind, summary, "
           "entity_id, category_id, created_at FROM documents")
    args = []
    if entity_id:
        sql += " WHERE entity_id=?"
        args.append(entity_id)
    sql += " ORDER BY id DESC LIMIT ? OFFSET ?"
    args += [limit, offset]
    rows = conn.execute(sql, args).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_document(doc_id):
    conn = get_conn()
    row = conn.execute("SELECT * FROM documents WHERE id=?", (doc_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def update_document(doc_id, **fields):
    """fields: summary / entity_id / category_id（传 None 表示置空，不传表示不改）。"""
    sets, args = [], []
    for k in ("summary", "entity_id", "category_id"):
        if k in fields:
            sets.append(f"{k}=?")
            args.append(fields[k])
    if not sets:
        return
    conn = get_conn()
    conn.execute(f"UPDATE documents SET {', '.join(sets)} WHERE id=?", args + [doc_id])
    conn.commit()
    conn.close()


def match_entity(topic):
    """按话题名模糊匹配 official_sites 实体（含别名），返回 entity_id 或 None。"""
    if not topic:
        return None
    topic = topic.strip()
    conn = get_conn()
    row = conn.execute(
        "SELECT id FROM official_sites WHERE entity=? OR ? LIKE '%'||entity||'%' OR entity LIKE '%'||?||'%' LIMIT 1",
        (topic, topic, topic),
    ).fetchone()
    if not row:
        row = conn.execute(
            "SELECT entity_id FROM entity_aliases WHERE alias=? OR ? LIKE '%'||alias||'%' OR alias LIKE '%'||?||'%' LIMIT 1",
            (topic, topic, topic),
        ).fetchone()
    conn.close()
    return row["id"] if row else None
