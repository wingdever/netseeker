"""Neo4j 图 schema：实体节点与关系的约束/索引。

精简后的图模型只有两个核心概念（不再把 SQLite 表结构镜像进图）：
- 节点 Entity：被图谱化的实体（官网/组织等），用 `name` + `sqlite_id` 标识；
  不把 categories / traits / products / subdomains 拆成独立节点标签。
- 关系（边）：实体之间的任意关系，类型由数据驱动（如 BELONGS_TO /
  RELATED_TO 等），无需预建约束。

约束同时是后续 SQLite -> Neo4j MERGE 幂等写入的锚点。
运行：  python -m core.graph.schema
"""
from __future__ import annotations

import os
from typing import List, Tuple

from .neo4j_client import get_session, verify_connectivity

# (约束名, 标签, 属性) —— 唯一性约束（IS UNIQUE）
# 仅对 Entity 节点建约束：sqlite_id 作为与 SQLite 对齐的 MERGE 锚点，
# name 作为按规范名查找的锚点。关系无需预建约束。
UNIQUE_CONSTRAINTS: List[Tuple[str, str, str]] = [
    ("ns_entity_id", "Entity", "sqlite_id"),
]

# (标签, 属性) —— 普通查找索引（不保证唯一）
INDEXES: List[Tuple[str, str]] = [
    ("Entity", "name"),
]


def init_graph_schema() -> dict:
    """创建全部约束与索引（均 IF NOT EXISTS，幂等）。返回创建结果摘要。

    若 Neo4j 不可达，抛出 RuntimeError，由调用方决定如何处理（如 app 启动
    时仅告警）。
    """
    if not verify_connectivity():
        raise RuntimeError(
            "无法连接 Neo4j（%s）。请先 `make neo4j-up` 并确保 NEO4J_* 配置正确。"
            % os.environ.get("NEO4J_URI", "bolt://localhost:7687")
        )
    created = {"constraints": [], "indexes": [], "errors": []}
    with get_session() as s:
        for name, label, prop in UNIQUE_CONSTRAINTS:
            try:
                s.run(
                    f"CREATE CONSTRAINT {name} IF NOT EXISTS "
                    f"FOR (n:{label}) REQUIRE n.{prop} IS UNIQUE"
                )
                created["constraints"].append(f"{label}.{prop}")
            except Exception as e:  # noqa: BLE001
                created["errors"].append(f"constraint {name}: {e}")
        for label, prop in INDEXES:
            try:
                s.run(
                    f"CREATE INDEX index_{label}_{prop} IF NOT EXISTS "
                    f"FOR (n:{label}) ON (n.{prop})"
                )
                created["indexes"].append(f"{label}.{prop}")
            except Exception as e:  # noqa: BLE001
                created["errors"].append(f"index {label}.{prop}: {e}")
    return created


def _main():
    try:
        result = init_graph_schema()
    except Exception as e:  # noqa: BLE001
        print("❌ 初始化 Neo4j schema 失败：", e)
        raise SystemExit(1)
    print("✅ Neo4j 图 schema 已就绪：")
    print("  约束：", ", ".join(result["constraints"]) or "（无）")
    print("  索引：", ", ".join(result["indexes"]) or "（无）")
    if result["errors"]:
        print("  ⚠ 部分失败：")
        for err in result["errors"]:
            print("   -", err)


if __name__ == "__main__":
    _main()
