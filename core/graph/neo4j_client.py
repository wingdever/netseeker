"""Neo4j 图数据库客户端（连接层）。

作为 netseeker 的「图中间层」基础设施：json/csv 与 SQLite 之间的图存储与
流转枢纽。本模块只负责连接与通用图操作，业务同步逻辑放在别的模块。

提供：
- 单例驱动 get_driver() 与按 database 的会话管理 get_session() / with_session
- 连通性校验 verify_connectivity()（连不上返回 False，不抛异常）
- 通用图操作：Cypher 执行、节点/关系的 CREATE 与 MERGE、查询、索引、统计
- 与 app 启动解耦：Neo4j 不可用时不会拖垮主应用

配置（环境变量，均在 .env 中）：
- NEO4J_URI       默认 bolt://localhost:7687
- NEO4J_USER      默认 neo4j
- NEO4J_PASSWORD  默认 password
- NEO4J_DATABASE  默认 neo4j
"""
from __future__ import annotations

import os
from contextlib import contextmanager
from typing import Any, Dict, List, Optional

# 应用启动时 app.py 已 load_dotenv()；这里再保底一次，使本模块单独导入时也生效
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from neo4j import GraphDatabase, Session, Result
from neo4j.exceptions import AuthError, ServiceUnavailable

# ---------- 配置 ----------
NEO4J_URI = os.environ.get("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USER = os.environ.get("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.environ.get("NEO4J_PASSWORD", "password")
NEO4J_DATABASE = os.environ.get("NEO4J_DATABASE", "neo4j")

# 单例驱动
_driver = None


def get_driver():
    """获取 Neo4j 驱动实例（单例，懒加载）。"""
    global _driver
    if _driver is None:
        _driver = GraphDatabase.driver(
            NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD)
        )
    return _driver


def close_driver():
    """关闭驱动（进程退出时调用）。"""
    global _driver
    if _driver is not None:
        _driver.close()
        _driver = None


def connectivity_status() -> str:
    """返回 Neo4j 连接状态：'ok' | 'auth_failed' | 'unreachable' | 'error'。

    区分「连上了但密码错(auth_failed)」与「根本连不上(unreachable)」，
    避免把认证失败误报成「未连接」。
    """
    try:
        get_driver().verify_connectivity()
        return "ok"
    except AuthError:
        return "auth_failed"
    except ServiceUnavailable:
        return "unreachable"
    except Exception:  # noqa: BLE001
        return "error"


def verify_connectivity() -> bool:
    """检测能否连上 Neo4j；连不上返回 False 而不抛异常。"""
    return connectivity_status() == "ok"


@contextmanager
def get_session(database: Optional[str] = None):
    """按 database 获取会话的上下文管理器（默认用 NEO4J_DATABASE）。"""
    driver = get_driver()
    session = driver.session(database=database or NEO4J_DATABASE)
    try:
        yield session
    finally:
        session.close()


def with_session(func):
    """装饰器：自动注入并管理 session（默认 database）。"""
    def wrapper(*args, **kwargs):
        with get_session() as session:
            return func(session, *args, **kwargs)
    return wrapper


@with_session
def execute_query(session: Session, query: str, params: Optional[Dict] = None) -> Result:
    """执行任意 Cypher，返回原始 Result（调用方自行消费）。"""
    return session.run(query, params or {})


# ---------- 节点 ----------
@with_session
def create_node(session: Session, label: str, properties: Dict[str, Any]) -> Optional[dict]:
    """CREATE 一个节点（可能重复；如需幂等请用 merge_node）。"""
    props_str = ", ".join(f"{k}: ${k}" for k in properties.keys())
    query = f"CREATE (n:{label} {{{props_str}}}) RETURN n"
    record = session.run(query, properties).single()
    return dict(record["n"]) if record else None


@with_session
def merge_node(session: Session, label: str, merge_props: Dict[str, Any],
               set_props: Optional[Dict[str, Any]] = None) -> dict:
    """MERGE 节点（按 merge_props 唯一键），并 SET 其余属性；返回节点字典。

    幂等写入的锚点：后续 SQLite->Neo4j 同步用 sqlite_id 做 merge_props。
    """
    params: Dict[str, Any] = dict(merge_props)
    set_clause = ""
    if set_props:
        set_items = ", ".join(f"n.{k} = ${k}_set" for k in set_props.keys())
        for k, v in set_props.items():
            params[f"{k}_set"] = v
        set_clause = f" SET {set_items}"
    merge_str = ", ".join(f"{k}: ${k}" for k in merge_props.keys())
    query = f"MERGE (n:{label} {{{merge_str}}}){set_clause} RETURN n"
    record = session.run(query, params).single()
    return dict(record["n"]) if record else {}


@with_session
def get_node_by_property(session: Session, label: str, key: str, value: Any) -> Optional[dict]:
    query = f"MATCH (n:{label} {{{key}: $value}}) RETURN n LIMIT 1"
    record = session.run(query, {"value": value}).single()
    return dict(record["n"]) if record else None


@with_session
def query_nodes(session: Session, label: str, filters: Optional[Dict] = None) -> List[dict]:
    if filters:
        where = " WHERE " + " AND ".join(f"n.{k} = ${k}" for k in filters.keys())
        query = f"MATCH (n:{label}){where} RETURN n"
        result = session.run(query, filters)
    else:
        query = f"MATCH (n:{label}) RETURN n"
        result = session.run(query)
    return [dict(r["n"]) for r in result]


# ---------- 关系 ----------
@with_session
def create_relationship(session: Session, from_label: str, from_match: Dict,
                        rel_type: str, to_label: str, to_match: Dict,
                        properties: Optional[Dict] = None) -> Optional[dict]:
    """CREATE 一条关系（两端节点须已存在）。"""
    from_str = ", ".join(f"{k}: ${k}_from" for k in from_match.keys())
    to_str = ", ".join(f"{k}: ${k}_to" for k in to_match.keys())
    params: Dict[str, Any] = {}
    for k, v in from_match.items():
        params[f"{k}_from"] = v
    for k, v in to_match.items():
        params[f"{k}_to"] = v
    props_part = ""
    if properties:
        for k, v in properties.items():
            params[k] = v
        props_part = " {" + ", ".join(f"{k}: ${k}" for k in properties.keys()) + "}"
    query = f"""
        MATCH (a:{from_label} {{{from_str}}}), (b:{to_label} {{{to_str}}})
        CREATE (a)-[r:{rel_type}{props_part}]->(b)
        RETURN a, r, b
    """
    record = session.run(query, params).single()
    if record:
        return {"from": dict(record["a"]), "relation": dict(record["r"]), "to": dict(record["b"])}
    return None


@with_session
def merge_relationship(session: Session, from_label: str, from_match: Dict,
                       rel_type: str, to_label: str, to_match: Dict,
                       properties: Optional[Dict] = None) -> Optional[dict]:
    """MERGE 关系（按两端匹配 + rel_type，已存在则不重复创建），可 SET 属性。"""
    from_str = ", ".join(f"{k}: ${k}_from" for k in from_match.keys())
    to_str = ", ".join(f"{k}: ${k}_to" for k in to_match.keys())
    params: Dict[str, Any] = {}
    for k, v in from_match.items():
        params[f"{k}_from"] = v
    for k, v in to_match.items():
        params[f"{k}_to"] = v
    set_clause = ""
    if properties:
        for k, v in properties.items():
            params[k] = v
        set_items = ", ".join(f"r.{k} = ${k}" for k in properties.keys())
        set_clause = f" SET {set_items}"
    query = f"""
        MATCH (a:{from_label} {{{from_str}}}), (b:{to_label} {{{to_str}}})
        MERGE (a)-[r:{rel_type}]->(b){set_clause}
        RETURN a, r, b
    """
    record = session.run(query, params).single()
    if record:
        return {"from": dict(record["a"]), "relation": dict(record["r"]), "to": dict(record["b"])}
    return None


# ---------- 索引 / 统计 ----------
@with_session
def create_index(session: Session, label: str, property_name: str) -> None:
    session.run(
        f"CREATE INDEX IF NOT EXISTS FOR (n:{label}) ON (n.{property_name})"
    )


@with_session
def get_graph_stats(session: Session) -> Dict[str, Any]:
    node_count = session.run("MATCH (n) RETURN count(n) AS c").single()["c"]
    rel_count = session.run("MATCH ()-[r]-() RETURN count(r) AS c").single()["c"]
    labels = session.run("CALL db.labels() YIELD label RETURN label").data()
    rel_types = session.run(
        "CALL db.relationshipTypes() YIELD relationshipType RETURN relationshipType"
    ).data()
    return {
        "node_count": node_count,
        "relationship_count": rel_count,
        "labels": [i["label"] for i in labels],
        "relationship_types": [i["relationshipType"] for i in rel_types],
    }


# ---------- 清理（仅开发用） ----------
@with_session
def clear_database(session: Session) -> None:
    session.run("MATCH (n) DETACH DELETE n")
