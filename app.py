"""NetSeeker Verifier - local web app.

Pipeline per topic:
  search(topic) -> [third-party urls]        (cross-source track)
  resolve official domains -> search within them -> [official urls]  (官网核验 track)
  fetch+extract each url (threaded, optional per-domain auth) -> sentences
  verify: TF-IDF clustering across both tracks -> claims + credibility
Serves a single-page UI and a small JSON API.
"""
import os
import subprocess as _subprocess
import re as _re
import time as _time
import sqlite3 as _sqlite3
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Optional

# 加载项目根目录的 .env（Neo4j 凭据 / 数据库路径等配置）。
# 必须先于 core/db 与 neo4j_client 的「模块级」环境变量读取执行，
# 否则 NEO4J_PASSWORD / NETSEEKER_DB 等会回落成默认值（曾导致 Neo4j 认证失败）。
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, Response, HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from core import db, search, fetch, extract, verify, official, report, summarize, kb, llm

from api.search_routes import router as search_router
from api.bilibili_routes import router as bili_router
from api.kg_routes import router as kg_router

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")
TEMPLATES_DIR = os.path.join(BASE_DIR, "templates")

app = FastAPI(title="NetSeeker Verifier")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
templates = Jinja2Templates(directory=TEMPLATES_DIR)

db.schema.init_db()
app.include_router(search_router)
app.include_router(bili_router)
app.include_router(kg_router)
db.seed.seed_official_sites()
db.seed.seed_llm_categories()

# Neo4j 图中间层 schema（约束/索引）：Neo4j 就绪则建，否则仅告警，不阻塞主应用
try:
    from core.graph.schema import init_graph_schema
    init_graph_schema()
    print("✅ Neo4j 图 schema 已初始化")
except Exception as _e:  # noqa: BLE001
    print(f"⚠ Neo4j 图 schema 未初始化（Neo4j 未运行或不可达）：{_e}")


# ---------------- request models ----------------
class JobRequest(BaseModel):
    topic: str
    num_sources: int = 8


class CredRequest(BaseModel):
    domain: str
    cookies: dict = {}
    headers: dict = {}
    note: str = ""


class ApiKeyRequest(BaseModel):
    provider_id: int
    key: str


class EntityRequest(BaseModel):
    entity: str

class DocUpdateRequest(BaseModel):
    summary: Optional[str] = None
    entity_id: Optional[int] = None
    category_id: Optional[int] = None


class OfficialRequest(BaseModel):
    entity: str
    domains: list = []
    note: str = ""
    org: str = ""
    intro: str = ""


# ---------------- background pipeline ----------------
def _fetch_one(r):
    url = r["url"]
    domain = fetch.domain_of(url)
    try:
        text = fetch.fetch(url, use_auth=True)
        sentences = extract.split_sentences(text)[:60]
        return {
            "url": url, "domain": domain, "title": r.get("title", ""), "kind": "thirdparty",
            "status": "done" if sentences else "empty",
            "sentence_count": len(sentences), "error": None, "sentences": sentences,
        }
    except Exception as e:  # noqa: BLE001
        return {
            "url": url, "domain": domain, "title": "", "kind": "thirdparty",
            "status": "error", "sentence_count": 0, "error": str(e)[:300],
            "sentences": [],
        }


def _store_doc(job_id, topic, src, kind):
    """管线钩子：把一条抓取来源落库为文档（正文 + 摘要），并自动关联实体。"""
    if src.get("status") != "done":
        return
    sents = src.get("sentences") or []
    if not sents:
        return
    content = "\n".join(sents)
    summary = summarize.summarize(content, topic=topic)
    entity_id = db.documents.match_entity(topic)
    db.documents.create_document(
        job_id, topic, src["url"], src["domain"],
        src.get("title") or src["domain"], kind, content, summary, entity_id,
    )


def run_job(job_id, topic, num_sources):
    try:
        db.jobs.update_job(job_id, status="searching")
        results = search.search(topic, num=num_sources)
        if not results:
            db.jobs.update_job(
                job_id, status="error",
                error="未搜到任何来源（搜索可能被网络拦截，可尝试更换 SEARCH_PROVIDER）",
                finished_at=_now_iso(),
            )
            return

        # ---- cross-source (third-party) track ----
        db.jobs.update_job(job_id, status="fetching")
        items = []
        with ThreadPoolExecutor(max_workers=5) as ex:
            futs = {ex.submit(_fetch_one, r): r for r in results}
            for fut in as_completed(futs):
                res = fut.result()
                db.jobs.insert_source(
                    job_id, res["url"], res["domain"], res.get("title", ""),
                    res["status"], res["kind"], res["sentence_count"], res["error"],
                )
                _store_doc(job_id, topic, res, "thirdparty")
                for s in res["sentences"]:
                    items.append({"domain": res["domain"], "sentence": s, "kind": "thirdparty"})

        # ---- 官网核验 (official) track ----
        domains, method = official.resolve_official_domains(topic, auto=True)
        if domains:
            db.jobs.update_job(job_id, status="official_fetch")
            off_items, off_sources = official.official_pages(topic, domains)
            for s in off_sources:
                db.jobs.insert_source(
                    job_id, s["url"], s["domain"], s.get("title", ""),
                    s["status"], "official", s["sentence_count"], s["error"],
                )
                _store_doc(job_id, topic, s, "official")
            items.extend(off_items)

        db.jobs.update_job(job_id, status="verifying")
        verifier = verify.Verifier()
        claims, overall, stats = verifier.verify(items, topic=topic)
        db.jobs.insert_claims(job_id, claims)
        db.jobs.update_job(
            job_id, status="done", overall_score=overall,
            relevant_count=stats["relevant"], off_topic_count=stats["off_topic"],
            finished_at=_now_iso(),
        )
    except Exception as e:  # noqa: BLE001
        db.jobs.update_job(job_id, status="error", error=str(e)[:500], finished_at=_now_iso())


def _now_iso():
    from datetime import datetime, timezone
    return datetime.now(timezone.utc).isoformat()


# ---------------- API ----------------
@app.get("/")
def index(request: Request):
    return HTMLResponse(templates.get_template("index.html").render(request=request))


@app.post("/api/jobs")
def create_job(req: JobRequest):
    topic = req.topic.strip()
    if not topic:
        raise HTTPException(400, "topic 不能为空")
    num = max(3, min(20, req.num_sources))
    jid = db.jobs.create_job(topic, num)
    threading.Thread(target=run_job, args=(jid, topic, num), daemon=True).start()
    return {"job_id": jid}


@app.get("/api/jobs")
def jobs():
    return {"jobs": db.jobs.list_jobs()}


@app.get("/api/jobs/{job_id}")
def job_detail(job_id: int):
    data = db.jobs.get_job(job_id)
    if not data:
        raise HTTPException(404, "任务不存在")
    return data


@app.get("/api/jobs/{job_id}/report")
def job_report(job_id: int):
    data = db.jobs.get_job(job_id)
    if not data:
        raise HTTPException(404, "任务不存在")
    md = report.build_markdown(data)
    return Response(
        md,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="netseeker-report-{job_id}.md"'},
    )


# ---------------- 文档库 ----------------
@app.get("/api/docs")
def list_docs(entity_id: int | None = None, limit: int = 100, offset: int = 0):
    return {"documents": db.documents.list_documents(entity_id, limit, offset)}


@app.get("/api/docs/{doc_id}")
def docs_detail(doc_id: int):
    d = db.documents.get_document(doc_id)
    if not d:
        raise HTTPException(404, "文档不存在")
    return d


@app.put("/api/docs/{doc_id}")
def docs_update(doc_id: int, req: DocUpdateRequest):
    fields = {}
    if req.summary is not None:
        fields["summary"] = req.summary
    if req.entity_id is not None:
        fields["entity_id"] = None if req.entity_id == -1 else req.entity_id
    if req.category_id is not None:
        fields["category_id"] = None if req.category_id == -1 else req.category_id
    db.documents.update_document(doc_id, **fields)
    return {"ok": True}


@app.post("/api/docs/{doc_id}/regen")
def docs_regen(doc_id: int):
    d = db.documents.get_document(doc_id)
    if not d:
        raise HTTPException(404, "文档不存在")
    summary = summarize.summarize(d["content"], topic=d.get("topic", ""), method="auto")
    db.documents.update_document(doc_id, summary=summary)
    return {"ok": True, "summary": summary}


# ---------- 会话台（对话式知识库问答） ----------
class ChatRequest(BaseModel):
    q: str
    model: str | None = None      # 可选：覆盖当前激活模型（模型实体 ID，如 "69"）
    mode: str | None = None       # 可选：指定回答模式（'retrieval' | 'llm' | 'llm-direct'）


@app.post("/api/chat")
def chat(req: ChatRequest):
    q = (req.q or "").strip()
    if not q:
        raise HTTPException(400, "q 不能为空")
    return kb.answer_query(q)


@app.get("/api/llm/models")
def llm_models():
    """返回所有可用模型列表 + 当前激活模型。"""
    return {"models": llm.list_models(), "active": llm.get_active()}


class LlmSwitchRequest(BaseModel):
    key: str                       # 模型实体 ID（如 "69"）


@app.post("/api/llm/switch")
def llm_switch(req: LlmSwitchRequest):
    """切换当前激活模型。"""
    try:
        llm.set_active(req.key)
    except ValueError as e:
        raise HTTPException(400, str(e))
    return {"ok": True, "active": llm.get_active()}


@app.get("/api/credentials")
def creds():
    return {"credentials": db.credentials.list_credentials()}


@app.post("/api/credentials")
def add_cred(req: CredRequest):
    domain = req.domain.strip().lower()
    if not domain:
        raise HTTPException(400, "domain 不能为空")
    db.credentials.set_credential(domain, req.cookies or {}, req.headers or {}, req.note or "")
    return {"ok": True, "domain": domain}


@app.delete("/api/credentials/{domain}")
def del_cred(domain: str):
    db.credentials.delete_credential(domain)
    return {"ok": True}


# ---------- API Keys ----------
@app.get("/api/apikeys")
def apikeys_list():
    conn = db.base.get_conn()
    rows = conn.execute("""
        SELECT a.id, a.provider_id, o.entity AS provider_name, a.key
        FROM apikeys a
        LEFT JOIN official_sites o ON o.id = a.provider_id
        ORDER BY o.entity, a.id
    """).fetchall()
    conn.close()
    return {"apikeys": [dict(r) for r in rows]}


@app.post("/api/apikeys")
def apikey_add(req: ApiKeyRequest):
    if not req.key.strip():
        raise HTTPException(400, "key 不能为空")
    conn = db.base.get_conn()
    # 确认 provider 存在
    row = conn.execute("SELECT id FROM official_sites WHERE id=?", (req.provider_id,)).fetchone()
    if not row:
        conn.close()
        raise HTTPException(400, f"厂商实体不存在：id={req.provider_id}")
    conn.execute("INSERT INTO apikeys(provider_id, key) VALUES(?, ?)", (req.provider_id, req.key.strip()))
    conn.commit()
    conn.close()
    return {"ok": True}


@app.delete("/api/apikeys/{kid}")
def apikey_del(kid: int):
    conn = db.base.get_conn()
    conn.execute("DELETE FROM apikeys WHERE id=?", (kid,))
    conn.commit()
    conn.close()
    return {"ok": True}


# ---------- 实体表（entities） ----------
class EntityCreate(BaseModel):
    name: str
    description: str | None = None
    category_ids: list[int] | None = None  # 支持多类目


class EntityUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    category_ids: list[int] | None = None  # 支持多类目


@app.get("/api/entities")
def get_entities():
    """获取所有实体（含类目关联）"""
    return {"entities": db.entities.list_entities()}


@app.post("/api/entities")
def create_entity(entity: EntityCreate):
    """创建实体（支持多类目关联）"""
    try:
        eid = db.entities.create_entity(
            entity.name, 
            entity.description or "", 
            entity.category_ids
        )
        return {"id": eid, "name": entity.name}
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.put("/api/entities/{entity_id}")
def update_entity(entity_id: int, entity: EntityUpdate):
    """更新实体（支持多类目关联）"""
    try:
        db.entities.update_entity(
            entity_id,
            name=entity.name,
            description=entity.description,
            category_ids=entity.category_ids
        )
        return {"message": "更新成功"}
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.delete("/api/entities/{entity_id}")
def delete_entity(entity_id: int):
    """删除实体"""
    db.entities.delete_entity(entity_id)
    return {"message": "删除成功"}


# 新增：实体类目关联 API
@app.get("/api/entity-categories")
def get_entity_categories():
    """获取所有实体类目关联"""
    conn = db.base.get_conn()
    rows = conn.execute(
        "SELECT ec.id, ec.entity_id, ec.category_id, "
        "e.name AS entity_name, c.name AS category_name "
        "FROM entity_categories ec "
        "JOIN entities e ON e.id=ec.entity_id "
        "JOIN categories c ON c.id=ec.category_id "
        "ORDER BY e.name, c.name"
    ).fetchall()
    conn.close()
    return {"entity_categories": [dict(r) for r in rows]}


@app.post("/api/entity-categories")
def add_entity_category(entity_id: int, category_id: int):
    """为实体添加类目"""
    conn = db.base.get_conn()
    try:
        conn.execute(
            "INSERT OR IGNORE INTO entity_categories(entity_id, category_id) VALUES(?,?)",
            (entity_id, category_id)
        )
        conn.commit()
        return {"ok": True}
    finally:
        conn.close()


@app.delete("/api/entity-categories")
def remove_entity_category(entity_id: int, category_id: int):
    """移除实体的类目"""
    conn = db.base.get_conn()
    conn.execute(
        "DELETE FROM entity_categories WHERE entity_id=? AND category_id=?",
        (entity_id, category_id)
    )
    conn.commit()
    conn.close()
    return {"ok": True}

# --------------- 官网登记表（official_sites） ---------------

@app.get("/api/official")
def official_list():
    return {"official_sites": db.official.list_official_sites()}


@app.post("/api/official")
def add_official(req: OfficialRequest):
    entity = req.entity.strip()
    if not entity:
        raise HTTPException(400, "entity 不能为空")
    doms = [d.strip().lower() for d in req.domains if d.strip()]
    if not doms:
        raise HTTPException(400, "domains 不能为空")
    eid = db.official.set_official_site(entity, doms, req.note or "", req.org or "", req.intro or "")
    return {"ok": True, "id": eid, "entity": entity}


@app.delete("/api/official/{eid}")
def del_official(eid: int):
    db.official.delete_official_site(eid)
    return {"ok": True}


# ---------- official sub-products / projects ----------
class SubRequest(BaseModel):
    entity_id: int
    name: str
    url: str = ""
    kind: str = "产品"
    intro: str = ""


@app.get("/api/official/subs")
def sub_list(entity_id: int | None = None):
    return {"subs": db.official.list_official_subdomains(entity_id)}


@app.post("/api/official/subs")
def add_sub(req: SubRequest):
    name = req.name.strip()
    if not req.entity_id or not name:
        raise HTTPException(400, "entity_id 与 name 均不能为空")
    try:
        db.official.set_official_subdomain(req.entity_id, name, req.url or "", req.kind or "产品", req.intro or "")
    except ValueError as e:  # noqa: BLE001
        raise HTTPException(400, str(e))
    return {"ok": True, "entity_id": req.entity_id, "name": name}


@app.delete("/api/official/subs/{sub_id}")
def del_sub(sub_id: int):
    db.official.delete_official_subdomain(sub_id)
    return {"ok": True}


# ---------- pending queue (AI 搜索补充 -> 用户逐个确认) ----------
class PendingRequest(BaseModel):
    ptype: str = "site"          # 'site' | 'sub'
    entity_id: int
    domains: list = []
    note: str = ""
    org: str = ""
    intro: str = ""
    name: str = ""
    url: str = ""
    kind: str = "产品"
    source: str = ""


@app.get("/api/official/pending")
def pending_list():
    return {"pending": db.official.list_pending(), "count": db.official.count_pending()}


@app.post("/api/official/pending")
def pending_add(req: PendingRequest):
    if not req.entity_id:
        raise HTTPException(400, "entity_id 不能为空")
    try:
        pid, skipped = db.official.add_pending(
            ptype=req.ptype or "site", entity_id=req.entity_id, domains=req.domains or [],
            note=req.note or "", org=req.org or "", intro=req.intro or "",
            name=req.name or "", url=req.url or "", kind=req.kind or "产品",
            source=req.source or "",
        )
    except ValueError as e:  # noqa: BLE001
        raise HTTPException(400, str(e))
    if pid is None:
        return {"ok": False, "skipped": skipped}
    return {"ok": True, "id": pid}


@app.post("/api/official/pending/{pid}/approve")
def pending_approve(pid: int):
    res = db.official.approve_pending(pid)
    if not res.get("ok"):
        raise HTTPException(404, res.get("error", "提案不存在"))
    return res


@app.post("/api/official/pending/{pid}/reject")
def pending_reject(pid: int):
    return db.official.reject_pending(pid)


# ---------- 免费额度表 ----------
class FreeRequest(BaseModel):
    id: int = 0                       # 0 = 新增；>0 = 更新
    name: str
    entity_id: int = 0               # 所属实体 id（对应 official_sites.id）
    free_note: str = ""
    url: str = ""
    category_id: int | None = None   # 所属类目 id（对应 categories.id）


@app.get("/api/free")
def free_list():
    return {"free": db.products.list_free_products()}


@app.post("/api/free")
def free_save(req: FreeRequest):
    name = req.name.strip()
    if not name:
        raise HTTPException(400, "产品名不能为空")
    try:
        db.products.set_free_product(req.id or 0, name, req.entity_id or None,
                            req.free_note or "", req.url or "", req.category_id or None)
    except ValueError as e:  # noqa: BLE001
        raise HTTPException(400, str(e))
    return {"ok": True}


@app.delete("/api/free/{fid}")
def free_del(fid: int):
    db.products.delete_free_product(fid)
    return {"ok": True}


# ---------- 付费价目表 ----------
class PaidRequest(BaseModel):
    id: int = 0
    name: str
    entity_id: int = 0              # 所属实体 id（对应 official_sites.id）
    url: str = ""
    prices: list = []                 # [{label, price, note}]
    note: str = ""


@app.get("/api/paid")
def paid_list():
    return {"paid": db.products.list_paid_products()}


@app.post("/api/paid")
def paid_save(req: PaidRequest):
    name = req.name.strip()
    if not name:
        raise HTTPException(400, "产品名不能为空")
    try:
        db.products.set_paid_product(req.id or 0, name, req.entity_id or None,
                            req.url or "", req.prices or [], req.note or "")
    except ValueError as e:  # noqa: BLE001
        raise HTTPException(400, str(e))
    return {"ok": True}


@app.delete("/api/paid/{pid}")
def paid_del(pid: int):
    db.products.delete_paid_product(pid)
    return {"ok": True}


# ---------- 实体别名表 ----------
# 别名 -> 规范实体名（对应 official_sites.entity）。业务表只存规范名，
# 别名仅用于搜索时命中。各业务表的「所属实体」录入只填规范名。
class AliasRequest(BaseModel):
    entity_id: int
    alias: str


@app.get("/api/aliases")
def get_aliases():
    """获取所有实体别名"""
    conn = db.entities.get_conn()
    try:
        rows = conn.execute(
            """
            SELECT 
                ea.id,
                ea.entity_id,
                ea.alias,
                e.name AS entity
            FROM entity_aliases ea
            JOIN entities e ON ea.entity_id = e.id
            ORDER BY e.name, ea.alias
            """
        ).fetchall()
        
        return {"aliases": [dict(row) for row in rows]}
    finally:
        conn.close()


@app.post("/api/aliases")
def alias_add(req: AliasRequest):
    alias = req.alias.strip()
    if not req.entity_id or not alias:
        raise HTTPException(400, "实体与别名均不能为空")
    try:
        db.aliases.set_alias(req.entity_id, alias)
    except ValueError as e:  # noqa: BLE001
        raise HTTPException(400, str(e))
    return {"ok": True, "entity_id": req.entity_id, "alias": alias}


@app.delete("/api/aliases")
def alias_del(entity_id: int, alias: str):
    db.aliases.delete_alias(entity_id, alias)
    return {"ok": True}


# ---------- 产品类目表 ----------
class CategoryRequest(BaseModel):
    name: str
    description: str = ""


class CategoryUpdateRequest(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None


@app.get("/api/categories")
def categories_list():
    return {"categories": db.categories.list_categories()}


@app.post("/api/categories")
def category_create(req: CategoryRequest):
    name = req.name.strip()
    if not name:
        raise HTTPException(400, "类目名不能为空")
    cid = db.categories.create_category(name, req.description or "")
    return {"ok": True, "id": cid, "name": name}


@app.put("/api/categories/{cid}")
def category_update(cid: int, req: CategoryUpdateRequest):
    try:
        db.categories.update_category(cid, name=req.name, description=req.description)
    except ValueError as e:  # noqa: BLE001
        raise HTTPException(400, str(e))
    return {"ok": True}


@app.delete("/api/categories/{cid}")
def category_delete(cid: int):
    db.categories.delete_category(cid)
    return {"ok": True}


# ---------- 类目继承关系（关联表） ----------
class CategoryRelationRequest(BaseModel):
    parent_id: int                       # 更宽泛（上级）类目 id
    child_id: int                        # 更细分（下级）类目 id
    relation_type: str = "inherit"       # 继承


@app.get("/api/category-relations")
def category_relations_list():
    return {"relations": db.categories.list_category_relations()}


@app.post("/api/category-relations")
def category_relation_add(req: CategoryRelationRequest):
    try:
        rid = db.categories.add_category_relation(
            req.parent_id, req.child_id, req.relation_type or "inherit"
        )
    except ValueError as e:  # noqa: BLE001
        raise HTTPException(400, str(e))
    return {"ok": True, "id": rid}


@app.delete("/api/category-relations/{rid}")
def category_relation_delete(rid: int):
    db.categories.delete_category_relation(rid)
    return {"ok": True}


# ---------- 绑定类目（实体 / 免费产品 / 付费产品） ----------
class BindCategoryRequest(BaseModel):
    category_id: Optional[int] = None    # 传 null 即解绑


@app.put("/api/official/{eid}/category")
def entity_bind_category(eid: int, req: BindCategoryRequest):
    try:
        db.categories.set_entity_category(eid, req.category_id)
    except ValueError as e:  # noqa: BLE001
        raise HTTPException(400, str(e))
    return {"ok": True}


@app.put("/api/free/{fid}/category")
def free_bind_category(fid: int, req: BindCategoryRequest):
    try:
        db.categories.set_free_category(fid, req.category_id)
    except ValueError as e:  # noqa: BLE001
        raise HTTPException(400, str(e))
    return {"ok": True}


@app.put("/api/paid/{pid}/category")
def paid_bind_category(pid: int, req: BindCategoryRequest):
    try:
        db.categories.set_paid_category(pid, req.category_id)
    except ValueError as e:  # noqa: BLE001
        raise HTTPException(400, str(e))
    return {"ok": True}


# ---------- 性状表 ----------
class TraitRequest(BaseModel):
    name: str
    description: str = ""


class TraitUpdateRequest(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None


@app.get("/api/traits")
def traits_list():
    return {"traits": db.traits.list_traits()}


@app.post("/api/traits")
def trait_create(req: TraitRequest):
    name = req.name.strip()
    if not name:
        raise HTTPException(400, "性状名不能为空")
    tid = db.traits.create_trait(name, req.description or "")
    return {"ok": True, "id": tid, "name": name}


@app.put("/api/traits/{tid}")
def trait_update(tid: int, req: TraitUpdateRequest):
    try:
        db.traits.update_trait(tid, name=req.name, description=req.description)
    except ValueError as e:  # noqa: BLE001
        raise HTTPException(400, str(e))
    return {"ok": True}


@app.delete("/api/traits/{tid}")
def trait_delete(tid: int):
    db.traits.delete_trait(tid)
    return {"ok": True}


# ---------- 符号表（symbols：id / name / description，name 不强制唯一） ----------
class SymbolRequest(BaseModel):
    name: str
    description: Optional[str] = None


class SymbolUpdateRequest(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None


@app.get("/api/symbols")
def symbols_list():
    return {"symbols": db.symbols.list_symbols()}


@app.post("/api/symbols")
def symbol_create(req: SymbolRequest):
    name = req.name.strip()
    if not name:
        raise HTTPException(400, "符号名不能为空")
    sid = db.symbols.create_symbol(name, req.description or "")
    return {"ok": True, "id": sid, "name": name}


@app.put("/api/symbols/{sid}")
def symbol_update(sid: int, req: SymbolUpdateRequest):
    try:
        db.symbols.update_symbol(sid, name=req.name, description=req.description)
    except ValueError as e:  # noqa: BLE001
        raise HTTPException(400, str(e))
    return {"ok": True}


@app.delete("/api/symbols/{sid}")
def symbol_delete(sid: int):
    db.symbols.delete_symbol(sid)
    return {"ok": True}


# ---------- 实体性状关联（关联表entity_traits） ----------
class EntityTraitRequest(BaseModel):
    entity_id: int                       # 实体 official_sites.id
    trait_id: int                       # 性状 traits.id
    metric: str = ""                    # 该实体在该性状上的参数指标（string）


class EntityTraitUpdateRequest(BaseModel):
    metric: Optional[str] = None        # 仅更新参数指标


@app.get("/api/entity-traits")
def entity_traits_list():
    return {"entity_traits": db.traits.list_entity_traits()}


@app.post("/api/entity-traits")
def entity_trait_add(req: EntityTraitRequest):
    try:
        rid = db.traits.add_entity_trait(req.entity_id, req.trait_id, req.metric or "")
    except ValueError as e:  # noqa: BLE001
        raise HTTPException(400, str(e))
    return {"ok": True, "id": rid}


@app.put("/api/entity-traits/{rid}")
def entity_trait_update(rid: int, req: EntityTraitUpdateRequest):
    db.traits.update_entity_trait(rid, metric=req.metric)
    return {"ok": True}


@app.delete("/api/entity-traits/{rid}")
def entity_trait_delete(rid: int):
    db.traits.delete_entity_trait(rid)
    return {"ok": True}


# ---------- 类目性状关联（关联表） ----------
class CategoryTraitRequest(BaseModel):
    category_id: int                     # 类目 categories.id
    trait_id: int                       # 性状 traits.id
    metric_range : str = ""             # 该类目在该性状上的参数指标范围（string）


class CategoryTraitUpdateRequest(BaseModel):
    metric_range: str = ""              # 该类目在该性状上的参数指标范围（string）


@app.get("/api/category-traits")
def category_traits_list():
    return {"category_traits": db.traits.list_category_traits()}


@app.post("/api/category-traits")
def category_trait_add(req: CategoryTraitRequest):
    try:
        rid = db.traits.add_category_trait(req.category_id, req.trait_id)
    except ValueError as e:  # noqa: BLE001
        raise HTTPException(400, str(e))
    return {"ok": True, "id": rid}


@app.put("/api/category-traits/{rid}")
def category_trait_update(rid: int, req: CategoryTraitUpdateRequest):
    db.traits.update_category_trait(rid, metric_range=req.metric_range)
    return {"ok": True}


@app.delete("/api/category-traits/{rid}")
def category_trait_delete(rid: int):
    db.traits.delete_category_trait(rid)
    return {"ok": True}


# ---------- 关系表 ----------
class RelationRequest(BaseModel):
    name: str
    description: str = ""
    category_ids: list[int] | None = None  # 支持多类目


class RelationUpdateRequest(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    category_ids: list[int] | None = None  # 支持多类目


@app.get("/api/relations")
def relations_list():
    return {"relations": db.relations.list_relations()}


@app.post("/api/relations")
def relation_create(req: RelationRequest):
    name = req.name.strip()
    if not name:
        raise HTTPException(400, "关系名不能为空")
    rid = db.relations.create_relation(name, req.description or "", req.category_ids)
    return {"ok": True, "id": rid, "name": name}


@app.put("/api/relations/{rid}")
def relation_update(rid: int, req: RelationUpdateRequest):
    try:
        db.relations.update_relation(rid, name=req.name, description=req.description, category_ids=req.category_ids)
    except ValueError as e:  # noqa: BLE001
        raise HTTPException(400, str(e))
    return {"ok": True}


@app.delete("/api/relations/{rid}")
def relation_delete(rid: int):
    db.relations.delete_relation(rid)
    return {"ok": True}


# 新增：关系类目关联 API
@app.get("/api/relation-categories")
def get_relation_categories():
    """获取所有关系类目关联"""
    return {"relation_categories": db.relation_categories.list_relation_categories()}


@app.post("/api/relation-categories")
def add_relation_category(relation_id: int, category_id: int):
    """为关系添加类目"""
    try:
        db.relation_categories.add_relation_category(relation_id, category_id)
        return {"ok": True}
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.delete("/api/relation-categories")
def remove_relation_category(relation_id: int, category_id: int):
    """移除关系的类目"""
    db.relation_categories.remove_relation_category(relation_id, category_id)
    return {"ok": True}


# ---------- 实体关联表（entity_relations） ----------
class EntityRelationRequest(BaseModel):
    entity_id: int                       # 实体 entities.id（源实体）
    relationship_id: int                 # 关系 relations.id
    to_entity_id: int                    # 实体 entities.id（目标实体）


class EntityRelationUpdateRequest(BaseModel):
    relationship_id: Optional[int] = None
    to_entity_id: Optional[int] = None


@app.get("/api/entity-relations")
def entity_relations_list():
    return {"entity_relations": db.relations.list_entity_relations()}


@app.post("/api/entity-relations")
def entity_relation_add(req: EntityRelationRequest):
    try:
        rid = db.relations.add_entity_relation(req.entity_id, req.relationship_id, req.to_entity_id)
    except ValueError as e:  # noqa: BLE001
        raise HTTPException(400, str(e))
    return {"ok": True, "id": rid}


@app.put("/api/entity-relations/{rid}")
def entity_relation_update(rid: int, req: EntityRelationUpdateRequest):
    db.relations.update_entity_relation(rid, relationship_id=req.relationship_id, to_entity_id=req.to_entity_id)
    return {"ok": True}


@app.delete("/api/entity-relations/{rid}")
def entity_relation_delete(rid: int):
    db.relations.delete_entity_relation(rid)
    return {"ok": True}


# ---------- 会话台：知识库检索问答 ----------
import json as _json


def _kb_j(domains):
    try:
        arr = _json.loads(domains or "[]")
    except Exception:  # noqa: BLE001
        arr = []
    return [str(x) for x in arr if x]


def _kb_first_url(domains):
    arr = _kb_j(domains)
    return ("https://" + arr[0]) if arr else ""


def _kb_prices(prices):
    try:
        arr = _json.loads(prices or "[]")
    except Exception:  # noqa: BLE001
        arr = []
    out = []
    for p in arr:
        if isinstance(p, dict):
            s = (p.get("label") or "")
            if p.get("price"):
                s += ("：" + str(p.get("price")))
            if s:
                out.append(s)
    return "；".join(out)


_KB_SPEC = [
    ("official_sites", "官网库", False, ["entity", "domains", "note", "org", "intro"],
     lambda r: r["entity"],
     lambda r: ("官方域名：" + "、".join(_kb_j(r["domains"])) +
                (("；" + (r["org"] or "")) if r["org"] else "")),
     lambda r: _kb_first_url(r["domains"])),
    ("free_products", "额度表", True, ["name", "free_note", "url"],
     lambda r: r["name"],
     lambda r: ("所属实体：" + (r["entity"] or "") + "；" + (r["free_note"] or "")),
     lambda r: r["url"] or ""),
    ("paid_products", "价目表", True, ["name", "note", "url", "prices"],
     lambda r: r["name"],
     lambda r: ("所属实体：" + (r["entity"] or "") + "；" +
                (_kb_prices(r["prices"]) or (r["note"] or ""))),
     lambda r: r["url"] or ""),
    ("credentials", "凭证库", False, ["domain", "note"],
     lambda r: r["domain"],
     lambda r: ("备注：" + (r["note"] or "")),
     lambda r: ""),
    ("entity_aliases", "别名表", True, ["alias"],
     lambda r: r["alias"],
     lambda r: ("对应实体：" + (r["entity"] or "")),
     lambda r: ""),
]


def _kb_search(conn, q):
    toks = []
    for t in _re.split(r"[\s,，。、；;:：!！?？()（）\[\]【】\"'’‘“”/\\.\-]+", q):
        t = t.strip()
        if t:
            toks.append(t)
    if not toks:
        toks = [q]
    matches = []
    for table, source, join, cols, title_fn, snip_fn, link_fn in _KB_SPEC:
        parts = []
        params = []
        for col in cols:
            conds = " OR ".join(f'"{col}" LIKE ?' for _t in toks)
            parts.append(f'(CASE WHEN {conds} THEN 1 ELSE 0 END)')
            for _t in toks:
                params.append(f"%{_t}%")
        score_expr = " + ".join(parts)
        join_sql = " LEFT JOIN official_sites o ON o.id = {table}.entity_id" if join else ""
        sel = "*" + (", o.entity AS entity" if join else "")
        try:
            rows = conn.execute(
                f'SELECT {sel}, ({score_expr}) AS _score FROM "{table}"{join_sql} '
                f'WHERE ({score_expr}) > 0 ORDER BY _score DESC LIMIT 20',
                params + params,
            ).fetchall()
        except Exception:  # noqa: BLE001
            continue
        for r in rows:
            snip = (snip_fn(r) or "").strip("；； ").strip() or "—"
            matches.append({
                "source": source,
                "title": title_fn(r) or "(未命名)",
                "snippet": snip,
                "link": link_fn(r) or "",
                "score": r["_score"],
            })
    matches.sort(key=lambda m: m["score"], reverse=True)
    return matches


def _kb_answer(q, matches):
    if not matches:
        return ("在知识库中没有找到与「" + q + "」直接相关的内容。\n"
                "你可以换个说法，或先到「实体表 → 官网库 / 厂商表 / 额度表 / 价目表」"
                "补充相关信息，再来问我。")
    lines = ["我在知识库中找到了 " + str(len(matches)) +
             " 条与「" + q + "」相关的信息（按相关度排序）：", ""]
    for m in matches[:8]:
        line = "· [" + m["source"] + "] " + m["title"]
        if m["snippet"] and m["snippet"] != "—":
            line += "：" + m["snippet"]
        lines.append(line)
    lines.append("")
    lines.append("（完整明细见上方引用条目；需要某条的具体链接或更多信息，告诉我即可。）")
    return "\n".join(lines)


# ---------- 会话台：流式输出（SSE） ----------
@app.post("/api/chat/stream")
def chat_stream(req: ChatRequest):
    q = (req.q or "").strip()
    if not q:
        raise HTTPException(400, "问题不能为空")

    # 如前端指定了模型，临时切换
    saved_active = None
    if req.model:
        try:
            saved_active = llm._load_active()
            llm.set_active(req.model)
        except ValueError:
            pass  # 忽略无效模型，用当前激活

    def _gen():
        try:
            # 根据 mode 参数选择不同的处理方式
            if req.mode == "llm-direct":
                # LLM 直答：直接调用 LLM，不检索知识库
                if not llm.is_configured():
                    yield "data: " + _json.dumps({
                        "type": "error",
                        "message": "LLM 未配置，请先在设置中配置 API Key"
                    }, ensure_ascii=False) + "\n\n"
                    return
                
                sys_p = "你是一个智能助手，请用简洁、友好的语言回答用户的问题。"
                for kind, text in llm.stream_chat(
                    [{"role": "system", "content": sys_p},
                     {"role": "user", "content": q}]
                ):
                    if text:
                        yield "data: " + _json.dumps({
                            "type": "delta",
                            "kind": kind,
                            "text": text
                        }, ensure_ascii=False) + "\n\n"
                yield "data: " + _json.dumps({
                    "type": "done",
                    "llm": True
                }, ensure_ascii=False) + "\n\n"
                
            elif req.mode == "llm":
                # LLM 增强：强制使用 LLM
                matches = kb.retrieve(q, top=12)
                yield "data: " + _json.dumps({
                    "type": "matches",
                    "matches": matches
                }, ensure_ascii=False) + "\n\n"
                
                if not llm.is_configured():
                    # LLM 未配置，降级为检索直答
                    if matches:
                        fb = kb._fallback_answer(q, matches)
                        yield "data: " + _json.dumps({
                            "type": "delta",
                            "kind": "answer",
                            "text": fb + "\n\n（注：LLM 未配置，已使用检索直答）"
                        }, ensure_ascii=False) + "\n\n"
                    else:
                        yield "data: " + _json.dumps({
                            "type": "delta",
                            "kind": "answer",
                            "text": "知识库中未找到相关信息，且 LLM 未配置。"
                        }, ensure_ascii=False) + "\n\n"
                    yield "data: " + _json.dumps({
                        "type": "done",
                        "llm": False
                    }, ensure_ascii=False) + "\n\n"
                    return
                
                # 构建提示词
                ctx = "\n".join(
                    "[%d] (%s) %s：%s" % (i + 1, m["source"], m["title"], m["snippet"])
                    for i, m in enumerate(matches[:12])
                ) if matches else "（无检索结果）"
                
                sys_p = (
                    '你是 NetSeeker 知识库的问答助手。只能依据下面提供的"知识库检索结果"回答用户问题，'
                    '用简体中文、条理清晰地作答；若检索结果不足以回答问题，请明确说明"知识库中未提供该信息"，'
                    '不要编造事实。可在回答末尾以"来源："列出引用的条目编号。'
                )
                user_p = "用户问题：%s\n\n知识库检索结果：\n%s" % (q, ctx)
                
                try:
                    for kind, text in llm.stream_chat(
                        [{"role": "system", "content": sys_p},
                         {"role": "user", "content": user_p}]
                    ):
                        if text:
                            yield "data: " + _json.dumps({
                                "type": "delta",
                                "kind": kind,
                                "text": text
                            }, ensure_ascii=False) + "\n\n"
                    yield "data: " + _json.dumps({
                        "type": "done",
                        "llm": True
                    }, ensure_ascii=False) + "\n\n"
                except Exception as e:
                    fb = kb._fallback_answer(q, matches) if matches else "LLM 调用失败"
                    yield "data: " + _json.dumps({
                        "type": "delta",
                        "kind": "answer",
                        "text": fb + "\n\n（注：LLM 生成失败：%s）" % e
                    }, ensure_ascii=False) + "\n\n"
                    yield "data: " + _json.dumps({
                        "type": "done",
                        "llm": False
                    }, ensure_ascii=False) + "\n\n"
                
            else:
                # 默认模式：检索直答，不使用 LLM
                for ev in kb.stream_answer(q, use_llm=False):
                    yield "data: " + _json.dumps(ev, ensure_ascii=False) + "\n\n"
                    
        finally:
            # 恢复原 active
            if saved_active is not None:
                try:
                    llm.set_active(saved_active)
                except Exception:
                    pass

    return StreamingResponse(
        _gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# ---------- 数据库操作台（SQL 控制台 + 快捷 CRUD 后端） ----------
_READ_KW = ("select", "pragma", "with", "explain", "values")


class DbQueryRequest(BaseModel):
    sql: str
    confirm: bool = False       # 写入/修改操作需二次确认
    limit: int = 200
    params: list = []             # 可选参数化占位符（?）对应的值


@app.get("/api/db/schema")
def db_schema():
    """返回所有业务表及其字段结构、行数，供前端建表下拉与快捷表单。"""
    conn = db.base.get_conn()
    try:
        rows = conn.execute(
            "SELECT name FROM sqlite_master "
            "WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        ).fetchall()
        out = []
        for r in rows:
            t = r["name"]
            t_esc = t.replace("'", "''")
            cols = conn.execute(f"PRAGMA table_info('{t_esc}')").fetchall()
            try:
                rc = conn.execute(f"SELECT COUNT(*) FROM '{t_esc}'").fetchone()[0]
            except Exception:  # noqa: BLE001
                rc = None
            out.append({
                "name": t,
                "columns": [
                    {"name": c["name"], "type": c["type"] or "",
                     "notnull": c["notnull"], "pk": c["pk"]}
                    for c in cols
                ],
                "rowcount": rc,
            })
        return {"tables": out}
    finally:
        conn.close()


def _db_is_write(sql: str) -> bool:
    s = sql.strip().lower()
    m = _re.match(r"\s*(\w+)", s)
    if not m:
        return False
    return m.group(1) not in _READ_KW


def _db_cell(v):
    if isinstance(v, (bytes, bytearray)):
        return f"<blob {len(v)} bytes>"
    return v


@app.post("/api/db/query")
def db_query(req: DbQueryRequest):
    sql = (req.sql or "").strip()
    if not sql:
        raise HTTPException(400, "SQL 不能为空")
    write = _db_is_write(sql)
    if write and not req.confirm:
        # 写入操作先返回 need_confirm，前端二次确认后再带 confirm=true 重发
        return {
            "need_confirm": True,
            "message": "这是一个写入/修改操作（INSERT / UPDATE / DELETE / DDL 等），"
                        "将直接改变数据库。请确认后再次执行。",
        }
    conn = db.base.get_conn()
    t0 = _time.time()
    try:
        if write:
            before = conn.total_changes
            if req.params:
                # 带参数：单语句参数化执行（安全，避免值内引号破坏 SQL）
                cur = conn.execute(sql, req.params)
                lastrowid = cur.lastrowid
                conn.commit()
                affected = conn.total_changes - before
                return {
                    "ok": True, "write": True, "affected": affected,
                    "statements": 1, "lastrowid": lastrowid,
                    "elapsed_ms": round((_time.time() - t0) * 1000, 2),
                }
            # 多语句按分号拆分顺序执行（已知限制：字符串内的分号不会被识别）
            stmts = [s.strip() for s in sql.split(";") if s.strip()]
            lastrowid = None
            for s in stmts:
                cur = conn.execute(s)
                if cur.lastrowid:
                    lastrowid = cur.lastrowid
            conn.commit()
            affected = conn.total_changes - before
            return {
                "ok": True, "write": True, "affected": affected,
                "statements": len(stmts), "lastrowid": lastrowid,
                "elapsed_ms": round((_time.time() - t0) * 1000, 2),
            }
        cur = conn.execute(sql, req.params or [])
        cols = [d[0] for d in cur.description] if cur.description else []
        rows = cur.fetchall()
        limit = max(1, min(2000, int(req.limit or 200)))
        out_rows = [{c: _db_cell(r[c]) for c in cols} for r in rows[:limit]]
        return {
            "ok": True, "write": False, "columns": cols, "rows": out_rows,
            "rowcount": len(rows), "returned": len(out_rows),
            "truncated": len(rows) > limit,
            "elapsed_ms": round((_time.time() - t0) * 1000, 2),
        }
    except _sqlite3.Error as e:
        try:
            conn.rollback()
        except Exception:  # noqa: BLE001
            pass
        raise HTTPException(400, "SQL 执行错误：" + str(e))
    finally:
        conn.close()

# =====================================================================




# ---------- 元工程：项目自述（只读） ----------
_META_OVERVIEW = [
    '<div class="li-note" style="margin-bottom:8px"><b>定位</b>：NetSeeker 是一个<b>本地</b> Web 应用，做两件事 —— ① AI驱动的互联网搜索引擎（给一个话题，多源抓取正文，用 TF-IDF 跨源聚类评估可信度）；② 结构化知识库（实体 / 产品 / 类目 / 性状的登记、检索与对话式问答）。</div>',
    '<div class="li-note" style="margin-bottom:8px"><b>认证管线</b>：search(topic) → 多源 URL → fetch+提取正文 → 中英文句切分 → TF-IDF 字符 n-gram 聚类（相似度阈值 0.42）→ 按独立域名支持数 + 官方印证 评可信度。双轨：第三方来源 + 官网核验轨（official.py 解析官方域名后站内抓取）。</div>',
    '<div class="li-note" style="margin-bottom:8px"><b>知识库设计</b>：以 official_sites（实体主表，带 id）为中枢，free_products / paid_products / official_subdomains / entity_aliases 都用 entity_id 关联；类目与性状通过 category_traits / entity_traits 多对多关联。所有数据存于本地 SQLite，仅本机使用。</div>',
    '<div class="li-note" style="margin-bottom:8px"><b>数据与安全</b>：SQL 控制台的写入操作强制二次确认；凭证明文存储，<b>勿提交仓库</b>；抓取并发上限 5、单源句子上限 60。</div>',
]


@app.get("/api/meta")
def meta_info():
    """只读项目自述：技术栈 / 目录结构 / 最近改动(git) / 记忆与配置概览。供「元工程」标签页展示。"""
    stack = [
        "FastAPI（Python）— 后端 API 与静态托管",
        "SQLite（netseeker.db）— 本地存储，仅本机",
        "Jinja2 服务端模板（templates/）+ 原生 ES Modules（static/js/*.js，零构建）",
        "uvicorn 启动（.venv/bin/python -m uvicorn app:app）",
    ]
    # 目录结构（限制深度，排除无关目录）
    tree = []
    for root, dirs, files in os.walk(BASE_DIR):
        dirs[:] = [d for d in dirs if d not in (".venv", ".git", "__pycache__", "node_modules") and not d.startswith(".")]
        depth = root[len(BASE_DIR):].count(os.sep)
        if depth > 2:
            dirs[:] = []
            continue
        rel = os.path.relpath(root, BASE_DIR)
        tree.append("./" if rel == "." else rel + "/")
        if depth < 2:
            for f in sorted(files):
                if f.endswith(".pyc"):
                    continue
                tree.append(("  " * (depth + 1)) + f)
    # 最近改动（git，优雅降级）
    git = []
    try:
        out = _subprocess.run(["git", "-C", BASE_DIR, "log", "--oneline", "-n", "12"],
                              capture_output=True, text=True, timeout=5)
        if out.returncode == 0:
            git = [ln.strip() for ln in out.stdout.splitlines() if ln.strip()]
    except Exception:
        git = []
    # 记忆与配置概览
    memory_dir = os.path.join(os.path.dirname(BASE_DIR), "infocrawler", ".workbuddy", "memory")
    memory = []
    try:
        memory = sorted(f for f in os.listdir(memory_dir) if f.endswith(".md"))
    except Exception:
        memory = []
    counts = {}
    try:
        conn = db.base.get_conn()
        for t in ("official_sites", "free_products", "paid_products", "categories", "traits", "category_traits", "entity_traits"):
            try:
                counts[t] = conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
            except Exception:
                pass
        conn.close()
    except Exception:
        pass
    return {
        "stack": stack,
        "tree": tree,
        "git": git,
        "memory": memory,
        "overview": _META_OVERVIEW,
        "config": {"counts": counts},
    }


# ---------- 元工程：项目文件浏览器（只读） ----------
_VIEWABLE_EXT = {".md", ".py", ".txt", ".json", ".csv", ".html", ".css", ".js",
                 ".sql", ".toml", ".yaml", ".yml", ".cfg", ".ini", ".log", ".rst", ".sh"}
_SKIP_DIRS = {".venv", ".git", "__pycache__", "node_modules"}
_MAX_FILE = 300 * 1024  # 单文件预览上限 300KB


def _safe_rel(path: str):
    """把相对路径规整到 BASE_DIR 内，越界返回 None。"""
    if not path:
        return ""
    rel = path.strip().lstrip("/\\")
    full = os.path.normpath(os.path.join(BASE_DIR, rel))
    base = os.path.normpath(BASE_DIR)
    if full != base and not full.startswith(base + os.sep):
        return None
    return rel


@app.get("/api/files")
def api_files(path: str = ""):
    """只读列出项目目录（排除隐藏目录与无关目录）。"""
    rel = _safe_rel(path)
    if rel is None:
        raise HTTPException(400, "非法路径")
    target = os.path.join(BASE_DIR, rel) if rel else BASE_DIR
    if not os.path.isdir(target):
        raise HTTPException(400, "不是目录")
    entries = []
    try:
        names = sorted(os.listdir(target))
    except Exception:
        names = []
    for n in names:
        if n.startswith(".") or n in _SKIP_DIRS:
            continue
        fp = os.path.join(target, n)
        try:
            if os.path.isdir(fp):
                entries.append({"name": n, "type": "dir", "size": None, "ext": None})
            else:
                ext = os.path.splitext(n)[1].lower()
                entries.append({"name": n, "type": "file", "size": os.path.getsize(fp), "ext": ext})
        except Exception:
            continue
    entries.sort(key=lambda e: (e["type"] != "dir", e["name"].lower()))
    parent = "" if not rel else os.path.dirname(rel)
    return {"path": rel, "parent": parent, "entries": entries}


@app.get("/api/file")
def api_file(path: str = ""):
    """只读读取单个项目文件内容（限文本类型，越界/二进制拒绝）。"""
    rel = _safe_rel(path)
    if rel is None:
        raise HTTPException(400, "非法路径")
    target = os.path.join(BASE_DIR, rel) if rel else BASE_DIR
    if not os.path.isfile(target):
        raise HTTPException(400, "不是文件")
    name = os.path.basename(target)
    ext = os.path.splitext(name)[1].lower()
    size = os.path.getsize(target)
    if ext not in _VIEWABLE_EXT:
        return {"path": rel, "name": name, "ext": ext, "size": size,
                "viewable": False, "content": "", "truncated": False,
                "reason": "不支持预览该类型（仅文本类文件）"}
    truncated = size > _MAX_FILE
    try:
        with open(target, "r", encoding="utf-8", errors="replace") as f:
            content = f.read(_MAX_FILE)
    except Exception as e:  # noqa: BLE001
        return {"path": rel, "name": name, "ext": ext, "size": size,
                "viewable": False, "content": "", "truncated": False, "reason": str(e)}
    return {"path": rel, "name": name, "ext": ext, "size": size,
            "viewable": True, "content": content, "truncated": truncated, "reason": ""}


#  CSV 批量导入子系统（独立模块 core/import_csv.py）
#  逻辑与路由见 core/import_csv.py；这里只负责挂载到 app。
# =====================================================================
from core.import_csv import register as _register_import_routes
_register_import_routes(app)