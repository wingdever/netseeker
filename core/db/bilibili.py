"""B站采集结果本地存储（netseeker.db）。

入库边界负责元数据归一化（去标签 / 时长转秒），保证无论数据来自
search_videos 还是其它来源，落库即干净（对应技能包「质量与元数据铁律」）。
"""
import re

from .base import get_conn, _now

_TAG_RE = re.compile(r"<[^>]+>")


def _strip_tags(s):
    return _TAG_RE.sub("", s or "").strip()


def parse_duration(value):
    """duration 可能是 int 秒 或 'MM:SS' / 'HH:MM:SS' 字符串。"""
    if isinstance(value, (int, float)):
        return int(value)
    if isinstance(value, str):
        parts = value.split(":")
        try:
            if len(parts) == 2:
                return int(parts[0]) * 60 + int(parts[1])
            if len(parts) == 3:
                return int(parts[0]) * 3600 + int(parts[1]) * 60 + int(parts[2])
        except ValueError:
            return 0
    return 0


def save_videos(items, keyword=""):
    conn = get_conn()
    c = conn.cursor()
    saved = 0
    for it in items or []:
        bvid = it.get("bvid")
        if not bvid:
            continue
        c.execute(
            """INSERT OR IGNORE INTO bilibili_videos
               (bvid, title, author, mid, play, duration, pubdate, url, keyword, created_at)
               VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (bvid, _strip_tags(it.get("title", "")), it.get("author"), it.get("mid"),
             int(it.get("play") or 0), parse_duration(it.get("duration")),
             int(it.get("pubdate") or 0),
             it.get("url"), keyword, _now()),
        )
        saved += c.rowcount
    conn.commit()
    conn.close()
    return saved


def list_videos(limit=50, offset=0, keyword=None):
    conn = get_conn()
    if keyword:
        rows = conn.execute(
            "SELECT * FROM bilibili_videos WHERE keyword=? ORDER BY id DESC LIMIT ? OFFSET ?",
            (keyword, limit, offset),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM bilibili_videos ORDER BY id DESC LIMIT ? OFFSET ?",
            (limit, offset),
        ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def count_videos(keyword=None):
    conn = get_conn()
    if keyword:
        n = conn.execute(
            "SELECT COUNT(*) FROM bilibili_videos WHERE keyword=?", (keyword,)
        ).fetchone()[0]
    else:
        n = conn.execute("SELECT COUNT(*) FROM bilibili_videos").fetchone()[0]
    conn.close()
    return n


def delete_video(vid):
    conn = get_conn()
    conn.execute("DELETE FROM bilibili_videos WHERE id=?", (vid,))
    conn.commit()
    conn.close()
