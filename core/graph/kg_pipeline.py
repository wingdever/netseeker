"""知识图谱构建流水线。

将搜索结果自动导入知识图谱的功能。
"""
from typing import List, Dict, Any

from core import search, fetch, extract
from .kg_service import kg_service


def crawl_to_kg(url: str, max_depth: int = 1) -> Dict[str, Any]:
    """爬取网页并导入知识图谱。"""
    results = []
    
    # 爬取网页
    text = fetch.fetch(url, use_auth=True)
    if not text:
        return {"error": "无法获取网页内容", "url": url}
    
    # 提取句子
    sentences = extract.split_sentences(text)
    full_text = "\n".join(sentences)
    
    # 导入知识图谱
    kg_result = kg_service.build_from_text(full_text, url)
    
    # 如果有子页面，递归处理
    if max_depth > 1:
        from core.crawler import Crawler
        crawler = Crawler(delay=1, max_depth=1)
        sub_results = crawler.crawl([url])
        
        for sub_result in sub_results:
            if sub_result.get("url") != url:
                sub_text = sub_result.get("content", "")
                if sub_text:
                    sub_kg_result = kg_service.build_from_text(sub_text, sub_result["url"])
                    results.append({
                        "url": sub_result["url"],
                        **sub_kg_result
                    })
    
    return {
        "url": url,
        "sentence_count": len(sentences),
        **kg_result,
        "sub_pages": results
    }


def search_to_kg(topic: str, num_sources: int = 5) -> Dict[str, Any]:
    """搜索主题并导入知识图谱。"""
    # 执行搜索
    search_results = search.search(topic, num=num_sources)
    
    kg_results = []
    total_entities = 0
    total_relations = 0
    
    for result in search_results:
        url = result.get("url")
        if not url:
            continue
        
        try:
            # 获取页面内容
            text = fetch.fetch(url, use_auth=True)
            if not text:
                continue
            
            # 提取句子
            sentences = extract.split_sentences(text)
            full_text = "\n".join(sentences[:60])  # 限制长度
            
            # 导入知识图谱
            kg_result = kg_service.build_from_text(full_text, url)
            
            kg_results.append({
                "url": url,
                "title": result.get("title", ""),
                **kg_result
            })
            
            total_entities += kg_result.get("entities_stored", 0)
            total_relations += kg_result.get("relations_stored", 0)
            
        except Exception as e:
            kg_results.append({
                "url": url,
                "error": str(e)
            })
    
    return {
        "topic": topic,
        "total_sources": len(kg_results),
        "total_entities_stored": total_entities,
        "total_relations_stored": total_relations,
        "sources": kg_results
    }


def batch_import_to_kg(urls: List[str]) -> List[Dict[str, Any]]:
    """批量导入多个URL到知识图谱。"""
    results = []
    for url in urls:
        try:
            result = crawl_to_kg(url)
            results.append(result)
        except Exception as e:
            results.append({
                "url": url,
                "error": str(e)
            })
    return results