"""CSV 批量导入子系统（独立模块）。

流程：
  agent 把要推送的知识写成 netseeker/imports/pending.csv，
  并在同目录 config.json 里写 {"target_table":"表名"} 指明目标表；
  用户在网页端「📥 CSV 导入」解析 -> 逐条「确认」(写入目标表)
  /「驳回」(流入 refuse.csv)。外键列用显示名，后端解析成 id，
  缺失的实体/类目/性状会自动新建（预览中标「将新建」）。

本模块只负责这套逻辑与路由；主 app 通过 register(app) 把它们挂上去。
"""
import os
import json
import csv as _csv
import datetime as _dt

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from core import db

# 项目根目录（本文件在 core/ 下，上溯两级）
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMPORT_DIR = os.path.join(ROOT_DIR, "imports")
os.makedirs(IMPORT_DIR, exist_ok=True)          # 启动时确保目录存在
PENDING_CSV = os.path.join(IMPORT_DIR, "pending.csv")
CONFIG_JSON = os.path.join(IMPORT_DIR, "config.json")
REFUSE_CSV = os.path.join(IMPORT_DIR, "refuse.csv")


# ---------- 外键解析：显示名 -> id（create=True 时新建缺失项） ----------
def _resolve_entity(name, create=False):
    name = (name or "").strip()
    if not name:
        return None, False, "实体名为空"
    conn = db.base.get_conn()
    r = conn.execute("SELECT id FROM official_sites WHERE entity=?", (name,)).fetchone()
    conn.close()
    if r:
        return r["id"], False, ""
    if create:
        return db.entities.create_entity(name), True, ""
    return None, True, ""        # 预览态：将新建


def _resolve_category(name, create=False):
    name = (name or "").strip()
    if not name:
        return None, False, "类目名为空"
    conn = db.base.get_conn()
    r = conn.execute("SELECT id FROM categories WHERE name=?", (name,)).fetchone()
    conn.close()
    if r:
        return r["id"], False, ""
    if create:
        return db.categories.create_category(name, ""), True, ""
    return None, True, ""


def _resolve_trait(name, create=False):
    name = (name or "").strip()
    if not name:
        return None, False, "性状名为空"
    conn = db.base.get_conn()
    r = conn.execute("SELECT id FROM traits WHERE name=?", (name,)).fetchone()
    conn.close()
    if r:
        return r["id"], False, ""
    if create:
        return db.traits.create_trait(name, ""), True, ""
    return None, True, ""


def _resolve_one(resolver_key, name, create):
    if resolver_key == "entity":
        return _resolve_entity(name, create)
    if resolver_key == "category":
        return _resolve_category(name, create)
    if resolver_key == "trait":
        return _resolve_trait(name, create)
    return None, False, "未知解析器：" + str(resolver_key)


def _is_dup(msg):
    return any(k in msg for k in ["已关联", "已存在", "已在", "跳过",
                              "该实体已关联", "该类目已关联"])


# ---------- CSV 辅助 ----------
def _csv_domains(s):
    s = (s or "").strip()
    if not s:
        return []
    try:
        arr = json.loads(s)
        if isinstance(arr, list):
            return [str(x).strip().lower() for x in arr if str(x).strip()]
    except Exception:
        pass
    return [d.strip().lower() for d in s.split(",") if d.strip()]


def _csv_prices(s):
    s = (s or "").strip()
    if not s:
        return []
    try:
        arr = json.loads(s)
        if isinstance(arr, list):
            return arr
    except Exception:
        pass
    return []


def _read_pending():
    if not os.path.exists(PENDING_CSV):
        return None, []
    with open(PENDING_CSV, newline="", encoding="utf-8-sig") as f:
        reader = _csv.DictReader(f)
        header = reader.fieldnames or []
        rows = [dict(r) for r in reader]
    return header, rows


def _write_pending(header, rows):
    cols = list(header) if header else (list(rows[0].keys()) if rows else [])
    with open(PENDING_CSV, "w", newline="", encoding="utf-8-sig") as f:
        w = _csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow({c: (r.get(c) or "") for c in cols})


def _remove_pending_line(line):
    header, rows = _read_pending()
    if not rows:
        return
    idx = line - 1
    if idx < 0 or idx >= len(rows):
        return
    del rows[idx]
    _write_pending(header, rows)


def _append_refuse(header, raw, reason):
    cols = list(header) + ["reason", "rejected_at"]
    write_header = (not os.path.exists(REFUSE_CSV)) or os.path.getsize(REFUSE_CSV) == 0
    with open(REFUSE_CSV, "a", newline="", encoding="utf-8-sig") as f:
        w = _csv.DictWriter(f, fieldnames=cols)
        if write_header:
            w.writeheader()
        row = {k: (raw.get(k) or "") for k in header}
        row["reason"] = reason or ""
        row["rejected_at"] = _dt.datetime.now().isoformat(timespec="seconds")
        w.writerow(row)


# ---------- 各目标表的 apply（id 已解析好） ----------
def _apply_official(v):
    conn = db.base.get_conn()
    r = conn.execute("SELECT 1 FROM official_sites WHERE entity=?", (v["entity"],)).fetchone()
    conn.close()
    if r:
        return "exists", "实体已存在，未覆盖"
    db.official.set_official_site(v["entity"], _csv_domains(v.get("domains")),
                        v.get("note", "") or "", v.get("org", "") or "", v.get("intro", "") or "")
    return "inserted", "已写入官网实体"


def _apply_sub(v):
    db.official.set_official_subdomain(v["entity_id"], v["name"], v.get("url", "") or "",
                               v.get("kind", "产品") or "产品", v.get("intro", "") or "")
    return "inserted", "已写入子产品"


def _apply_free(v):
    conn = db.base.get_conn()
    r = conn.execute("SELECT 1 FROM free_products WHERE entity_id=? AND name=?",
                     (v["entity_id"], v["name"])).fetchone()
    conn.close()
    if r:
        return "exists", "免费产品已存在，未重复写入"
    db.products.set_free_product(0, v["name"], v["entity_id"], v.get("free_note", "") or "",
                        v.get("url", "") or "")
    return "inserted", "已写入免费产品"


def _apply_paid(v):
    conn = db.base.get_conn()
    r = conn.execute("SELECT 1 FROM paid_products WHERE entity_id=? AND name=?",
                     (v["entity_id"], v["name"])).fetchone()
    conn.close()
    if r:
        return "exists", "付费产品已存在，未重复写入"
    db.products.set_paid_product(0, v["name"], v["entity_id"], v.get("url", "") or "",
                        _csv_prices(v.get("prices")), v.get("note", "") or "")
    return "inserted", "已写入付费产品"


def _apply_alias(v):
    conn = db.base.get_conn()
    r = conn.execute("SELECT 1 FROM entity_aliases WHERE entity_id=? AND alias=?",
                     (v["entity_id"], v["alias"])).fetchone()
    conn.close()
    if r:
        return "exists", "别名已存在，未重复写入"
    db.aliases.set_alias(v["entity_id"], v["alias"])
    return "inserted", "已写入别名"


def _apply_category(v):
    conn = db.base.get_conn()
    r = conn.execute("SELECT 1 FROM categories WHERE name=?", (v["name"],)).fetchone()
    conn.close()
    if r:
        return "exists", "类目已存在，未重复写入"
    db.categories.create_category(v["name"], v.get("description", "") or "")
    return "inserted", "已写入类目"


def _apply_trait(v):
    conn = db.base.get_conn()
    r = conn.execute("SELECT 1 FROM traits WHERE name=?", (v["name"],)).fetchone()
    conn.close()
    if r:
        return "exists", "性状已存在，未重复写入"
    db.traits.create_trait(v["name"], v.get("description", "") or "")
    return "inserted", "已写入性状"


def _apply_catrel(v):
    db.categories.add_category_relation(v["parent_id"], v["child_id"], v.get("relation_type", "inherit") or "inherit")
    return "inserted", "已写入继承关系"


def _apply_entity_trait(v):
    db.traits.add_entity_trait(v["entity_id"], v["trait_id"], v.get("metric", "") or "")
    return "inserted", "已写入实体性状关联"


def _apply_category_trait(v):
    db.traits.add_category_trait(v["category_id"], v["trait_id"])
    return "inserted", "已写入类目性状关联"


# fk: csv列名 -> {"res":解析器键, "target":解析后写入的字段}
IMPORT_SPECS = {
    "official_sites": {
        "label": "官网实体",
        "columns": ["entity", "domains", "note", "org", "intro"],
        "required": ["entity"], "fk": {},
        "apply": _apply_official,
    },
    "official_subdomains": {
        "label": "子产品/项目",
        "columns": ["entity", "name", "url", "kind", "intro"],
        "required": ["entity", "name"], "fk": {"entity": {"res": "entity", "target": "entity_id"}},
        "apply": _apply_sub,
    },
    "free_products": {
        "label": "免费额度",
        "columns": ["entity", "name", "free_note", "url"],
        "required": ["entity", "name"], "fk": {"entity": {"res": "entity", "target": "entity_id"}},
        "apply": _apply_free,
    },
    "paid_products": {
        "label": "付费价目",
        "columns": ["entity", "name", "url", "prices", "note"],
        "required": ["entity", "name"], "fk": {"entity": {"res": "entity", "target": "entity_id"}},
        "apply": _apply_paid,
    },
    "entity_aliases": {
        "label": "实体别名",
        "columns": ["entity", "alias"],
        "required": ["entity", "alias"], "fk": {"entity": {"res": "entity", "target": "entity_id"}},
        "apply": _apply_alias,
    },
    "categories": {
        "label": "类目",
        "columns": ["name", "description"],
        "required": ["name"], "fk": {},
        "apply": _apply_category,
    },
    "traits": {
        "label": "性状",
        "columns": ["name", "description"],
        "required": ["name"], "fk": {},
        "apply": _apply_trait,
    },
    "category_relations": {
        "label": "类目继承关系",
        "columns": ["parent", "child", "relation_type"],
        "required": ["parent", "child"],
        "fk": {"parent": {"res": "category", "target": "parent_id"},
                 "child": {"res": "category", "target": "child_id"}},
        "apply": _apply_catrel,
    },
    "entity_traits": {
        "label": "实体性状关联",
        "columns": ["entity", "trait", "metric"],
        "required": ["entity", "trait"],
        "fk": {"entity": {"res": "entity", "target": "entity_id"},
               "trait": {"res": "trait", "target": "trait_id"}},
        "apply": _apply_entity_trait,
    },
    "category_traits": {
        "label": "类目性状关联",
        "columns": ["category", "trait"],
        "required": ["category", "trait"],
        "fk": {"category": {"res": "category", "target": "category_id"},
               "trait": {"res": "trait", "target": "trait_id"}},
        "apply": _apply_category_trait,
    },
}


def _exists(table, v):
    conn = db.base.get_conn()
    try:
        if table == "official_sites":
            r = conn.execute("SELECT 1 FROM official_sites WHERE entity=?",
                             (v.get("entity"),)).fetchone()
        elif table == "traits":
            r = conn.execute("SELECT 1 FROM traits WHERE name=?", (v.get("name"),)).fetchone()
        elif table == "categories":
            r = conn.execute("SELECT 1 FROM categories WHERE name=?", (v.get("name"),)).fetchone()
        elif table == "entity_aliases":
            r = conn.execute("SELECT 1 FROM entity_aliases WHERE entity_id=? AND alias=?",
                             (v.get("entity_id"), v.get("alias"))).fetchone()
        elif table == "free_products":
            r = conn.execute("SELECT 1 FROM free_products WHERE entity_id=? AND name=?",
                             (v.get("entity_id"), v.get("name"))).fetchone()
        elif table == "paid_products":
            r = conn.execute("SELECT 1 FROM paid_products WHERE entity_id=? AND name=?",
                             (v.get("entity_id"), v.get("name"))).fetchone()
        elif table == "entity_traits":
            r = conn.execute("SELECT 1 FROM entity_traits WHERE entity_id=? AND trait_id=?",
                             (v.get("entity_id"), v.get("trait_id"))).fetchone()
        elif table == "category_traits":
            r = conn.execute("SELECT 1 FROM category_traits WHERE category_id=? AND trait_id=?",
                             (v.get("category_id"), v.get("trait_id"))).fetchone()
        elif table == "category_relations":
            r = conn.execute(
                "SELECT 1 FROM category_relations WHERE parent_id=? AND child_id=? AND relation_type=?",
                (v.get("parent_id"), v.get("child_id"), v.get("relation_type") or "inherit")).fetchone()
        else:
            r = None
        return bool(r)
    finally:
        conn.close()


def _get_preview():
    """返回解析结果 dict；出错抛 ValueError（由端点转成 400）。"""
    if not os.path.exists(CONFIG_JSON):
        raise ValueError("imports/config.json 不存在（请先写入目标表配置）")
    with open(CONFIG_JSON, encoding="utf-8") as f:
        cfg = json.load(f)
    table = cfg.get("target_table")
    if not table or table not in IMPORT_SPECS:
        raise ValueError("config.json 的 target_table 无效：" + str(table))
    header, rows = _read_pending()
    if header is None:
        raise ValueError("imports/pending.csv 不存在")
    spec = IMPORT_SPECS[table]
    expected = spec["columns"]
    out = []
    for i, raw in enumerate(rows):
        line = i + 1
        v = {c: (raw.get(c) or "").strip() for c in expected}
        status, msgs, resolved, err = "ok", [], {}, False
        for col, info in spec["fk"].items():
            rid, will_create, e = _resolve_one(info["res"], v.get(col, ""), False)
            if e:
                err = True
                msgs.append(e)
                continue
            v[info["target"]] = rid
            resolved[col] = (f"{v.get(col, '')}（将新建 ✓）" if will_create
                              else f"{v.get(col, '')} ✓")
        for c in spec.get("required", []):
            if not v.get(c):
                err = True
                msgs.append("缺少必填列：" + c)
        if err:
            status = "error"
        elif _exists(table, v):
            status = "exists"
        out.append({"line": line,
                     "raw": {c: v.get(c, "") for c in expected},
                     "resolved": resolved, "status": status})
    return {"target_table": table, "label": spec["label"],
            "header": expected, "rows": out}


def _process_row(table, line, action, reason):
    """确认/驳回单条。返回结果 dict。"""
    header, rows = _read_pending()
    if not rows or line < 1 or line > len(rows):
        return {"ok": False, "status": "missing", "message": "该行已不存在（可能已处理）"}
    raw = rows[line - 1]
    if action == "reject":
        _append_refuse(header, raw, reason)
        _remove_pending_line(line)
        return {"ok": True, "status": "rejected", "message": "已移入 refuse.csv"}
    # accept
    spec = IMPORT_SPECS[table]
    expected = spec["columns"]
    v = {c: (raw.get(c) or "").strip() for c in expected}
    for col, info in spec["fk"].items():
        rid, _, e = _resolve_one(info["res"], v.get(col, ""), True)
        if e:
            return {"ok": False, "status": "error", "message": e}
        v[info["target"]] = rid
    for c in spec.get("required", []):
        if not v.get(c):
            return {"ok": False, "status": "error", "message": "缺少必填列：" + c}
    try:
        status, msg = spec["apply"](v)
    except ValueError as e:
        status = "exists" if _is_dup(str(e)) else "error"
        msg = str(e)
    except Exception as e:  # noqa: BLE001
        status, msg = "error", str(e)[:200]
    if status == "error":
        return {"ok": False, "status": "error", "message": msg}
    _remove_pending_line(line)
    return {"ok": True, "status": status, "message": msg}


# ---------- 路由（APIRouter，register(app) 时挂到主 app） ----------
router = APIRouter()


class ImportRowRequest(BaseModel):
    line: int
    action: str                 # 'accept' | 'reject'
    reason: str = ""


class ImportBulkRequest(BaseModel):
    action: str                 # 'accept' | 'reject'
    only_ok: bool = True        # accept 时只处理非 error 行


@router.get("/api/import/preview")
def import_preview():
    try:
        return _get_preview()
    except ValueError as e:
        raise HTTPException(400, str(e))


@router.post("/api/import/row")
def import_row(req: ImportRowRequest):
    try:
        p = _get_preview()
    except ValueError as e:
        raise HTTPException(400, str(e))
    return _process_row(p["target_table"], req.line, req.action, req.reason)


@router.post("/api/import/bulk")
def import_bulk(req: ImportBulkRequest):
    try:
        p = _get_preview()
    except ValueError as e:
        raise HTTPException(400, str(e))
    table = p["target_table"]
    rows = p["rows"]
    if req.action == "accept" and req.only_ok:
        rows = [r for r in rows if r["status"] != "error"]
    lines = sorted([r["line"] for r in rows], reverse=True)  # 倒序删行保持索引稳定
    acc = rej = err = 0
    for ln in lines:
        res = _process_row(table, ln, req.action, "")
        if res.get("status") == "rejected":
            rej += 1
        elif res.get("ok"):
            acc += 1
        else:
            err += 1
    return {"ok": True, "accepted": acc, "rejected": rej, "errors": err}


@router.get("/api/import/state")
def import_state():
    try:
        p = _get_preview()
        n = len(p["rows"])
        table = p["target_table"]
        label = p["label"]
    except Exception:  # noqa: BLE001
        n, table, label = 0, None, None
    refuse_n = 0
    if os.path.exists(REFUSE_CSV):
        try:
            with open(REFUSE_CSV, encoding="utf-8-sig") as f:
                refuse_n = max(0, sum(1 for _ in _csv.reader(f)) - 1)
        except Exception:  # noqa: BLE001
            refuse_n = 0
    return {"pending": n, "target_table": table, "label": label, "refuse": refuse_n}


@router.get("/api/import/refuse")
def import_refuse():
    if not os.path.exists(REFUSE_CSV):
        raise HTTPException(404, "refuse.csv 不存在")
    return FileResponse(REFUSE_CSV, media_type="text/csv; charset=utf-8",
                        filename="refuse.csv")


def register(app):
    """把 CSV 导入路由挂到主 FastAPI app 上。"""
    app.include_router(router)
