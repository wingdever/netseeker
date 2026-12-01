"""实体别名表。

同一实体常有多种叫法（如「B站」与「哔哩哔哩」）。各业务表只存规范实体
的 entity_id，别名仅用于搜索时命中（alias -> entity_id -> 实体）。
"""
from .base import get_conn, _name_map, _entity_name


def list_aliases():
    conn = get_conn()
    rows = conn.execute(
        "SELECT id, entity_id, alias FROM entity_aliases ORDER BY entity_id, alias"
    ).fetchall()
    names = _name_map(conn)
    conn.close()
    return [{"id": r["id"], "entity_id": r["entity_id"],
             "entity": names.get(r["entity_id"], ""), "alias": r["alias"]} for r in rows]


def set_alias(entity_id, alias):
    if not entity_id:
        raise ValueError("实体不能为空")
    alias = (alias or "").strip()
    if not alias:
        raise ValueError("别名不能为空")
    name = _entity_name(entity_id)
    if name and name == alias:
        raise ValueError("别名不能与规范名相同")
    conn = get_conn()
    conn.execute(
        "INSERT OR IGNORE INTO entity_aliases(entity_id, alias) VALUES(?,?)",
        (entity_id, alias),
    )
    conn.commit()
    conn.close()


def delete_alias(entity_id, alias):
    conn = get_conn()
    conn.execute(
        "DELETE FROM entity_aliases WHERE entity_id=? AND alias=?",
        (entity_id, alias),
    )
    conn.commit()
    conn.close()


def get_alias_map():
    """alias -> 规范实体名，供搜索解析用。"""
    conn = get_conn()
    rows = conn.execute(
        "SELECT a.alias, o.entity FROM entity_aliases a JOIN official_sites o ON o.id=a.entity_id"
    ).fetchall()
    conn.close()
    return {r["alias"]: r["entity"] for r in rows}
