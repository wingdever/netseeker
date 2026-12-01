"""知识图谱 API 路由"""
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from typing import List, Dict, Optional

from core.graph.kg_service import kg_service, Entity, Relation
from core.graph.kg_pipeline import crawl_to_kg, search_to_kg, batch_import_to_kg

router = APIRouter(prefix="/api/kg")


class EntityRequest(BaseModel):
    name: str
    label: str
    properties: Optional[Dict] = None


class RelationRequest(BaseModel):
    from_entity: EntityRequest
    relation_type: str
    to_entity: EntityRequest
    properties: Optional[Dict] = None


class TextToKGRequest(BaseModel):
    text: str
    source_url: Optional[str] = ""


@router.post("/entity")
def create_entity(entity: EntityRequest):
    """创建实体"""
    if entity.label not in ["Organization", "Person", "Product", "Technology", "Concept", "Domain"]:
        raise HTTPException(400, "无效的实体类型")
    
    try:
        ent = Entity(name=entity.name, label=entity.label, properties=entity.properties)
        result = kg_service.upsert_entity(ent)
        return {"ok": True, "entity": result}
    except Exception as e:
        raise HTTPException(500, str(e))


@router.get("/entity")
def get_entity(name: str = Query(..., description="实体名称"), 
               label: Optional[str] = Query(None, description="实体类型")):
    """查询实体"""
    try:
        results = kg_service.query_entity(name, label)
        return {"results": results}
    except Exception as e:
        raise HTTPException(500, str(e))


@router.get("/entity/{entity_name}/related")
def get_related_entities(entity_name: str, label: str = Query("Organization", description="实体类型")):
    """获取相关实体"""
    try:
        results = kg_service.get_related_entities(entity_name, label)
        return {"results": results}
    except Exception as e:
        raise HTTPException(500, str(e))


@router.post("/relation")
def create_relation(relation: RelationRequest):
    """创建关系"""
    try:
        from_ent = Entity(
            name=relation.from_entity.name,
            label=relation.from_entity.label,
            properties=relation.from_entity.properties
        )
        to_ent = Entity(
            name=relation.to_entity.name,
            label=relation.to_entity.label,
            properties=relation.to_entity.properties
        )
        rel = Relation(
            from_entity=from_ent,
            relation_type=relation.relation_type,
            to_entity=to_ent,
            properties=relation.properties
        )
        result = kg_service.upsert_relation(rel)
        return {"ok": True, "relation": result}
    except Exception as e:
        raise HTTPException(500, str(e))


@router.post("/build")
def build_from_text(req: TextToKGRequest):
    """从文本构建知识图谱"""
    if not req.text.strip():
        raise HTTPException(400, "文本不能为空")
    
    try:
        result = kg_service.build_from_text(req.text, req.source_url)
        return result
    except Exception as e:
        raise HTTPException(500, str(e))


@router.get("/path")
def get_path(
    from_name: str = Query(..., description="起始实体名"),
    from_label: str = Query("Organization", description="起始实体类型"),
    to_name: str = Query(..., description="目标实体名"),
    to_label: str = Query("Organization", description="目标实体类型"),
    max_depth: int = Query(3, description="最大路径深度")
):
    """查找两个实体之间的路径"""
    try:
        paths = kg_service.get_path_between_entities(from_name, from_label, to_name, to_label, max_depth)
        return {"paths": paths}
    except Exception as e:
        raise HTTPException(500, str(e))


@router.get("/stats")
def get_stats():
    """获取知识图谱统计信息"""
    try:
        stats = kg_service.get_stats()
        return stats
    except Exception as e:
        raise HTTPException(500, str(e))


# ---------------- 流水线 API ----------------
class CrawlToKGRequest(BaseModel):
    url: str
    max_depth: int = 1


class SearchToKGRequest(BaseModel):
    topic: str
    num_sources: int = 5


class BatchImportRequest(BaseModel):
    urls: List[str]


@router.post("/pipeline/crawl")
def pipeline_crawl(req: CrawlToKGRequest):
    """爬取网页并导入知识图谱"""
    if not req.url.strip():
        raise HTTPException(400, "URL 不能为空")
    
    try:
        result = crawl_to_kg(req.url, req.max_depth)
        return result
    except Exception as e:
        raise HTTPException(500, str(e))


@router.post("/pipeline/search")
def pipeline_search(req: SearchToKGRequest):
    """搜索主题并导入知识图谱"""
    if not req.topic.strip():
        raise HTTPException(400, "主题不能为空")
    
    try:
        result = search_to_kg(req.topic, req.num_sources)
        return result
    except Exception as e:
        raise HTTPException(500, str(e))


@router.post("/pipeline/batch")
def pipeline_batch(req: BatchImportRequest):
    """批量导入URL到知识图谱"""
    if not req.urls:
        raise HTTPException(400, "URL列表不能为空")
    
    try:
        results = batch_import_to_kg(req.urls)
        return {"results": results}
    except Exception as e:
        raise HTTPException(500, str(e))


@router.get("/graph")
def get_graph():
    """返回全局知识图谱（所有实体节点 + 关系），供前端力导向渲染。

    不限定标签：无论 Neo4j 中是统一的 Entity 还是 kg_service 写入的其他标签，
    都会被当作「实体节点 + 关系边」渲染。Neo4j 不可达时返回 ok=False。
    """
    try:
        from core.graph.neo4j_client import get_session, connectivity_status
        status = connectivity_status()
        if status != "ok":
            reason = {
                "auth_failed": "neo4j_auth_failed",
                "unreachable": "neo4j_unreachable",
            }.get(status, "neo4j_error")
            return {"ok": False, "reason": reason,
                    "nodes": [], "edges": [], "stats": {"node_count": 0, "edge_count": 0}}
        with get_session() as s:
            # neo4j driver 6.x 默认把节点/关系返回为纯 dict（仅属性，无 element_id/labels），
            # 故用 elementId()/labels() 函数显式取 id 与标签
            node_rows = s.run(
                "MATCH (n) RETURN n, elementId(n) AS id, labels(n) AS labels"
            ).data()
            rel_rows = s.run(
                "MATCH (a)-[r]->(b) RETURN elementId(a) AS src, "
                "elementId(b) AS tgt, type(r) AS rel"
            ).data()
        seen = set()
        nodes = []
        for row in node_rows:
            nid = row["id"]
            if nid in seen:
                continue
            seen.add(nid)
            props = row["n"] or {}
            labels = row["labels"] or []
            nodes.append({
                "id": nid,
                "labels": labels,
                "name": props.get("name") or props.get("entity") or nid,
                "type": props.get("type") or (labels[0] if labels else ""),
                "props": props,
            })
        edges = [
            {"source": r["src"], "target": r["tgt"], "label": r["rel"]}
            for r in rel_rows
        ]
        return {
            "ok": True,
            "nodes": nodes,
            "edges": edges,
            "stats": {"node_count": len(nodes), "edge_count": len(edges)},
        }
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "reason": "error", "error": str(e),
                "nodes": [], "edges": [], "stats": {"node_count": 0, "edge_count": 0}}


class DeleteNodeRequest(BaseModel):
    id: str  # Neo4j elementId


@router.post("/node/delete")
def delete_node(req: DeleteNodeRequest):
    """永久删除某个结点（DETACH DELETE，同时删除其所有关系）。

    由前端图谱台「删除结点」按钮触发，前端已做二次确认。
    """
    try:
        from core.graph.neo4j_client import get_session, connectivity_status
        status = connectivity_status()
        if status != "ok":
            reason = {
                "auth_failed": "neo4j_auth_failed",
                "unreachable": "neo4j_unreachable",
            }.get(status, "neo4j_error")
            return {"ok": False, "reason": reason}
        with get_session() as s:
            res = s.run(
                "MATCH (n) WHERE elementId(n) = $id DETACH DELETE n",
                {"id": req.id},
            )
            counters = res.consume().counters
        return {
            "ok": True,
            "deleted_nodes": counters.nodes_deleted,
            "deleted_rels": counters.relationships_deleted,
        }
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "reason": "error", "error": str(e)}