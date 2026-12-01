"""搜索和爬虫相关的API路由"""
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from core import crawler, search_index

router = APIRouter(prefix="/api")


class CrawlRequest(BaseModel):
    url: str
    max_depth: int = 2
    delay: int = 1


@router.post("/crawl")
def crawl(req: CrawlRequest):
    """爬取网页并建立索引"""
    url = req.url.strip()
    if not url:
        raise HTTPException(400, "url 不能为空")
    
    try:
        cr = crawler.Crawler(delay=req.delay, max_depth=req.max_depth)
        sitemap_urls = cr.crawl_with_sitemap(url)
        seed_urls = [url] + sitemap_urls
        
        results = cr.crawl(seed_urls)
        
        idx = search_index.SearchIndex()
        added_count = 0
        for result in results:
            page_id = idx.add_page(
                url=result["url"],
                title=result["title"],
                content=result["content"],
                meta_description=result["meta_description"],
                domain=result["domain"],
                crawled_at=result["crawled_at"]
            )
            if page_id:
                added_count += 1
        
        return {
            "ok": True,
            "total_crawled": len(results),
            "total_indexed": added_count,
            "urls": [r["url"] for r in results]
        }
    except Exception as e:
        raise HTTPException(500, str(e))


@router.get("/search/local")
def search_local(query: str = Query(..., description="搜索关键词"), limit: int = 10):
    """搜索本地索引"""
    if not query.strip():
        raise HTTPException(400, "query 不能为空")
    
    idx = search_index.SearchIndex()
    results = idx.search(query, limit=limit)
    
    return {"results": results}


@router.get("/pages/{page_id}")
def get_page(page_id: int):
    """获取网页详细内容"""
    idx = search_index.SearchIndex()
    page = idx.get_page(page_id)
    
    if not page:
        raise HTTPException(404, "页面不存在")
    
    return page


@router.get("/search/stats")
def search_stats():
    """获取搜索索引统计信息"""
    idx = search_index.SearchIndex()
    return idx.get_stats()


@router.delete("/pages/{page_id}")
def delete_page(page_id: int):
    """删除网页及其索引"""
    idx = search_index.SearchIndex()
    success = idx.delete_page(page_id)
    
    if not success:
        raise HTTPException(404, "页面不存在")
    
    return {"ok": True}