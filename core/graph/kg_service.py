"""知识图谱服务。

提供从文本提取实体关系、构建知识图谱的核心功能。
"""
import re
from typing import Dict, List, Tuple, Any, Optional
from dataclasses import dataclass

from core import llm
from .neo4j_client import (
    create_node, create_relationship, get_node_by_property, query_nodes,
    create_index, get_graph_stats, execute_query
)

# 预设的实体类型标签
ENTITY_LABELS = {
    "ORG": "Organization",      # 组织/公司
    "PERSON": "Person",         # 人物
    "PRODUCT": "Product",       # 产品
    "TECHNOLOGY": "Technology", # 技术
    "CONCEPT": "Concept",       # 概念
    "DOMAIN": "Domain",         # 领域/行业
}

# 预设的关系类型
RELATION_TYPES = {
    "HAS_PRODUCT": "HAS_PRODUCT",           # 拥有产品
    "DEVELOPED_BY": "DEVELOPED_BY",         # 由...开发
    "USES_TECHNOLOGY": "USES_TECHNOLOGY",   # 使用技术
    "BELONGS_TO": "BELONGS_TO",             # 属于
    "RELATED_TO": "RELATED_TO",             # 相关
    "FOUNDED_BY": "FOUNDED_BY",             # 由...创立
    "PART_OF": "PART_OF",                   # 属于...的一部分
}


@dataclass
class Entity:
    """实体数据结构。"""
    name: str
    label: str  # ENTITY_LABELS 中的标签
    properties: Optional[Dict] = None


@dataclass
class Relation:
    """关系数据结构。"""
    from_entity: Entity
    relation_type: str  # RELATION_TYPES 中的类型
    to_entity: Entity
    properties: Optional[Dict] = None


class KGService:
    """知识图谱服务类。"""
    
    def __init__(self):
        # 索引改为懒加载：首次写入时再连 Neo4j 建索引，
        # 避免 import 阶段就连接数据库导致 Neo4j 不可用时拖垮主应用启动
        self._indexes_ready = False
    
    def _init_indexes(self):
        """初始化必要的索引。"""
        for label in ENTITY_LABELS.values():
            create_index(label, "name")

    def _ensure_indexes(self):
        """懒加载索引：首次写入时建立；Neo4j 不可用时仅告警不抛，避免拖垮调用。"""
        if self._indexes_ready:
            return
        try:
            self._init_indexes()
            self._indexes_ready = True
        except Exception as e:  # noqa: BLE001
            print(f"⚠ Neo4j 索引建立失败（Neo4j 可能未运行或认证失败）：{e}")
    
    def extract_entities_from_text(self, text: str) -> List[Entity]:
        """从文本中提取实体。
        
        使用 LLM 进行实体识别和分类。
        """
        if not llm.is_configured():
            # 降级：使用简单规则提取实体
            return self._simple_entity_extraction(text)
        
        try:
            prompt = f"""
            请从以下文本中识别并提取实体，按 JSON 格式输出：
            文本：{text[:2000]}
            
            实体类型包括：
            - Organization（组织/公司）
            - Person（人物）
            - Product（产品）
            - Technology（技术）
            - Concept（概念）
            - Domain（领域/行业）
            
            输出格式：{{"entities": [{{"name": "实体名", "label": "类型", "properties": {{"描述": "..."}}}}]}}
            只输出 JSON，不要其他内容。
            """
            
            response = llm.chat([{"role": "user", "content": prompt}], temperature=0.1)
            import json
            result = json.loads(response)
            return [Entity(**e) for e in result.get("entities", [])]
        except Exception:
            return self._simple_entity_extraction(text)
    
    def _simple_entity_extraction(self, text: str) -> List[Entity]:
        """简单规则的实体提取（降级方案）。"""
        entities = []
        
        # 提取可能的组织名（中文常见公司名模式）
        org_patterns = [
            r'([\u4e00-\u9fa5]{2,}(?:公司|集团|科技|技术|网络|软件|数据|智能|信息))',
            r'([A-Z][a-zA-Z0-9]+(?:\s+[A-Z][a-zA-Z0-9]+)*)',
        ]
        
        for pattern in org_patterns:
            for match in re.findall(pattern, text):
                name = match.strip()
                if len(name) >= 2:
                    entities.append(Entity(name=name, label="Organization", properties={"source": "rule_based"}))
        
        return entities
    
    def extract_relations_from_text(self, text: str, entities: List[Entity]) -> List[Relation]:
        """从文本中提取实体之间的关系。"""
        if not llm.is_configured() or not entities:
            return self._simple_relation_extraction(text, entities)
        
        try:
            entity_names = [e.name for e in entities]
            prompt = f"""
            已知实体列表：{entity_names}
            
            请从以下文本中识别这些实体之间的关系：
            文本：{text[:2000]}
            
            关系类型包括：HAS_PRODUCT, DEVELOPED_BY, USES_TECHNOLOGY, BELONGS_TO, RELATED_TO, FOUNDED_BY, PART_OF
            
            输出格式：{{"relations": [{{"from": "实体名1", "relation": "关系类型", "to": "实体名2"}}]}}
            只输出 JSON，不要其他内容。
            """
            
            response = llm.chat([{"role": "user", "content": prompt}], temperature=0.1)
            import json
            result = json.loads(response)
            
            relations = []
            for rel in result.get("relations", []):
                from_ent = next((e for e in entities if e.name == rel["from"]), None)
                to_ent = next((e for e in entities if e.name == rel["to"]), None)
                if from_ent and to_ent:
                    relations.append(Relation(
                        from_entity=from_ent,
                        relation_type=rel["relation"],
                        to_entity=to_ent
                    ))
            return relations
        except Exception:
            return self._simple_relation_extraction(text, entities)
    
    def _simple_relation_extraction(self, text: str, entities: List[Entity]) -> List[Relation]:
        """简单规则的关系提取（降级方案）。"""
        relations = []
        
        # 简单的共现关系检测
        org_entities = [e for e in entities if e.label == "Organization"]
        product_entities = [e for e in entities if e.label == "Product"]
        
        # 如果组织和产品都存在，假设存在 HAS_PRODUCT 关系
        for org in org_entities:
            for product in product_entities:
                if org.name in text and product.name in text:
                    # 检查是否在相近位置出现
                    org_pos = text.find(org.name)
                    product_pos = text.find(product.name)
                    if abs(org_pos - product_pos) < 200:
                        relations.append(Relation(
                            from_entity=org,
                            relation_type="HAS_PRODUCT",
                            to_entity=product
                        ))
        
        return relations
    
    def upsert_entity(self, entity: Entity) -> dict:
        """插入或更新实体。"""
        self._ensure_indexes()
        # 先检查是否已存在
        existing = get_node_by_property(entity.label, "name", entity.name)
        if existing:
            # 更新现有节点
            props = entity.properties or {}
            props["name"] = entity.name
            execute_query(
                f"MATCH (n:{entity.label} {{name: $name}}) SET n += $props RETURN n",
                {"name": entity.name, "props": props}
            )
            return existing
        
        # 创建新节点
        props = {"name": entity.name}
        if entity.properties:
            props.update(entity.properties)
        return create_node(entity.label, props)
    
    def upsert_relation(self, relation: Relation) -> Optional[dict]:
        """插入或更新关系。"""
        self._ensure_indexes()
        # 确保两端实体存在
        self.upsert_entity(relation.from_entity)
        self.upsert_entity(relation.to_entity)
        
        # 检查是否已存在相同关系
        query = f"""
            MATCH (a:{relation.from_entity.label} {{name: $from_name}})-[r:{relation.relation_type}]->(b:{relation.to_entity.label} {{name: $to_name}})
            RETURN r
        """
        result = execute_query(query, {
            "from_name": relation.from_entity.name,
            "to_name": relation.to_entity.name
        })
        
        if result.single():
            # 更新现有关系属性
            if relation.properties:
                query = f"""
                    MATCH (a:{relation.from_entity.label} {{name: $from_name}})-[r:{relation.relation_type}]->(b:{relation.to_entity.label} {{name: $to_name}})
                    SET r += $props
                    RETURN a, r, b
                """
                result = execute_query(query, {
                    "from_name": relation.from_entity.name,
                    "to_name": relation.to_entity.name,
                    "props": relation.properties
                })
                record = result.single()
                if record:
                    return {
                        "from": dict(record["a"]),
                        "relation": dict(record["r"]),
                        "to": dict(record["b"])
                    }
            return None
        
        # 创建新关系
        return create_relationship(
            from_label=relation.from_entity.label,
            from_match={"name": relation.from_entity.name},
            rel_type=relation.relation_type,
            to_label=relation.to_entity.label,
            to_match={"name": relation.to_entity.name},
            properties=relation.properties
        )
    
    def build_from_text(self, text: str, source_url: str = "") -> Dict[str, int]:
        """从文本构建知识图谱。"""
        # 提取实体
        entities = self.extract_entities_from_text(text)
        
        # 提取关系
        relations = self.extract_relations_from_text(text, entities)
        
        # 存储实体
        entity_count = 0
        for entity in entities:
            if self.upsert_entity(entity):
                entity_count += 1
        
        # 存储关系
        relation_count = 0
        for relation in relations:
            if self.upsert_relation(relation):
                relation_count += 1
        
        return {
            "entities_extracted": len(entities),
            "entities_stored": entity_count,
            "relations_extracted": len(relations),
            "relations_stored": relation_count,
            "source_url": source_url
        }
    
    def query_entity(self, name: str, label: Optional[str] = None) -> List[dict]:
        """查询实体。"""
        if label:
            return query_nodes(label, {"name": name})
        # 遍历所有标签查找
        results = []
        for lbl in ENTITY_LABELS.values():
            nodes = query_nodes(lbl, {"name": name})
            results.extend(nodes)
        return results
    
    def get_related_entities(self, entity_name: str, entity_label: str) -> List[Dict[str, Any]]:
        """获取相关实体。"""
        query = f"""
            MATCH (a:{entity_label} {{name: $name}})-[r]-(b)
            RETURN a, type(r) as relation_type, b, labels(b)[0] as b_label
        """
        result = execute_query(query, {"name": entity_name})
        return [
            {
                "from": dict(record["a"]),
                "relation_type": record["relation_type"],
                "to": dict(record["b"]),
                "to_label": record["b_label"]
            }
            for record in result
        ]
    
    def get_path_between_entities(self, from_name: str, from_label: str, 
                                  to_name: str, to_label: str, 
                                  max_depth: int = 3) -> List[List[Dict]]:
        """查找两个实体之间的路径。"""
        query = f"""
            MATCH path = shortestPath((a:{from_label} {{name: $from_name}})-[*1..{max_depth}]-(b:{to_label} {{name: $to_name}}))
            RETURN path
        """
        result = execute_query(query, {
            "from_name": from_name,
            "to_name": to_name
        })
        
        paths = []
        for record in result:
            path = record["path"]
            nodes = [dict(n) for n in path.nodes]
            rels = [{"type": r.type, "properties": dict(r)} for r in path.relationships]
            paths.append({"nodes": nodes, "relationships": rels})
        
        return paths
    
    def get_stats(self) -> Dict:
        """获取图谱统计信息。"""
        return get_graph_stats()


# 全局实例
kg_service = KGService()