"""B站采集相关 API 路由（依据技能包 02-B站 公开元数据路径）。"""
import time

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from core import bilibili as bili, db

router = APIRouter(prefix="/api")


class BiliSearchRequest(BaseModel):
    keyword: str
    page: int = 1
    order: str = "click"
    page_size: int = 20


class BiliSaveRequest(BaseModel):
    keyword: str = ""
    items: list = []


@router.post("/bilibili/search")
def bili_search(req: BiliSearchRequest):
    kw = (req.keyword or "").strip()
    if not kw:
        raise HTTPException(400, "keyword 不能为空")
    page = max(1, min(50, int(req.page)))
    ps = max(1, min(50, int(req.page_size)))
    t0 = time.time()
    try:
        items = bili.search_videos(kw, page=page, order=req.order, page_size=ps)
    except bili.BilibiliBlocked as e:
        return {"ok": False, "blocked": True, "error": str(e), "items": []}
    except bili.BilibiliError as e:
        raise HTTPException(502, str(e))
    return {
        "ok": True,
        "keyword": kw,
        "count": len(items),
        "elapsed_ms": round((time.time() - t0) * 1000, 1),
        "items": items,
    }


@router.post("/bilibili/save")
def bili_save(req: BiliSaveRequest):
    if not req.items:
        raise HTTPException(400, "items 不能为空")
    saved = db.bilibili.save_videos(req.items, req.keyword or "")
    return {"ok": True, "saved": saved}


@router.get("/bilibili/history")
def bili_history(limit: int = 50, offset: int = 0, keyword: str = ""):
    kw = keyword or None
    return {
        "items": db.bilibili.list_videos(limit, offset, kw),
        "total": db.bilibili.count_videos(kw),
    }


@router.delete("/bilibili/history/{vid}")
def bili_delete(vid: int):
    db.bilibili.delete_video(vid)
    return {"ok": True}
