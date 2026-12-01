"""统一的 LLM 调用层（OpenAI 兼容，多厂商多模型）。

数据来源：SQLite 数据库（类目 + 实体 + 性状体系 + apikeys 表）。
- llm_provider 类目 → 厂商实体（official_sites），apikeys 表存储 api_key，entity_traits 存储 base_url
- llm_model 类目 → 模型实体（official_sites），entity_traits 存储 model_id / is_free / provider_entity_id

激活模型状态（active）保存在 config.json 的 "active" 字段，值为模型实体 ID（如 "69"）。
环境变量 NETSEEKER_LLM_* 仍可覆盖（最高优先级）。

config.json 只保留：
    {"active": "69"}   # 模型实体 ID
"""
import json
import os
import urllib.request
import urllib.error

from core.db.base import get_conn

# 环境变量覆盖（高优先级，兼容旧用法）
ENV_BASE_URL = "NETSEEKER_LLM_BASE_URL"
ENV_API_KEY = "NETSEEKER_LLM_API_KEY"
ENV_MODEL = "NETSEEKER_LLM_MODEL"

DEFAULT_BASE_URL = "https://api.openai.com/v1"
DEFAULT_MODEL = "gpt-4o-mini"

# 项目根目录（core/llm.py -> 上级即 netseeker 根）
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_PATH = os.environ.get("NETSEEKER_CONFIG", os.path.join(_ROOT, "config.json"))

# 性状名常量（与 DB seed 一致）
_T_BASE_URL = "base_url"
_T_MODEL_ID = "model_id"
_T_IS_FREE = "is_free"
_T_PROVIDER_EID = "provider_entity_id"


# -----------------------------------------------------------------------
# DB 查询辅助
# -----------------------------------------------------------------------

def _trait_id(conn, name):
    """按性状名取 trait_id，缓存到模块级 dict。"""
    if not hasattr(_trait_id, "_cache"):
        _trait_id._cache = {}
    if name in _trait_id._cache:
        return _trait_id._cache[name]
    row = conn.execute("SELECT id FROM traits WHERE name=?", (name,)).fetchone()
    tid = row["id"] if row else None
    _trait_id._cache[name] = tid
    return tid


def _get_entity_trait(conn, entity_id, trait_name):
    """取某实体某性状的 metric 值，不存在返回 None。"""
    tid = _trait_id(conn, trait_name)
    if not tid:
        return None
    row = conn.execute(
        "SELECT metric FROM entity_traits WHERE entity_id=? AND trait_id=?",
        (entity_id, tid),
    ).fetchone()
    return row["metric"] if row else None


def _set_entity_trait(conn, entity_id, trait_name, metric):
    """写入/更新实体性状（upsert）。"""
    tid = _trait_id(conn, trait_name)
    if not tid:
        return
    conn.execute(
        """INSERT INTO entity_traits(entity_id, trait_id, metric)
           VALUES(?, ?, ?)
           ON CONFLICT(entity_id, trait_id) DO UPDATE SET metric=excluded.metric""",
        (entity_id, tid, metric),
    )


def _get_api_key(conn, provider_id):
    """从 apikeys 表取厂商的第一个 API Key，不存在返回 None。"""
    row = conn.execute(
        "SELECT key FROM apikeys WHERE provider_id=? ORDER BY id LIMIT 1",
        (provider_id,),
    ).fetchone()
    return row["key"] if row else None


def _category_id(conn, name):
    """按类目名取 category_id。"""
    row = conn.execute("SELECT id FROM categories WHERE name=?", (name,)).fetchone()
    return row["id"] if row else None


def _db_list_providers():
    """从 DB 查询所有 LLM 厂商实体（含 llm_provider 类目及其子类目，如聚合平台/模型厂商）。

    返回 [{entity_id, name, base_url, api_key}, ...]
    """
    conn = get_conn()
    cid = _category_id(conn, "llm_provider")
    if not cid:
        conn.close()
        return []
    # 查出 llm_provider 的所有直接子类目（inherit 关系）
    child_rows = conn.execute(
        "SELECT child_id FROM category_relations WHERE parent_id=? AND relation_type='inherit'",
        (cid,),
    ).fetchall()
    all_cids = [cid] + [r["child_id"] for r in child_rows]
    placeholders = ",".join("?" * len(all_cids))
    rows = conn.execute(
        f"SELECT id, entity FROM official_sites WHERE category_id IN ({placeholders}) ORDER BY entity",
        all_cids,
    ).fetchall()
    result = []
    for r in rows:
        result.append({
            "entity_id": r["id"],
            "name": r["entity"],
            "base_url": _get_entity_trait(conn, r["id"], _T_BASE_URL) or "",
            "api_key": _get_api_key(conn, r["id"]) or "",
        })
    conn.close()
    return result


def _db_list_models():
    """从 DB 查询所有 LLM 模型实体。

    返回 [{entity_id, model_name, model_id, is_free, provider_entity_id, provider_name}, ...]
    """
    conn = get_conn()
    cid = _category_id(conn, "llm_model")
    if not cid:
        conn.close()
        return []
    rows = conn.execute(
        "SELECT id, entity FROM official_sites WHERE category_id=? ORDER BY entity",
        (cid,),
    ).fetchall()
    result = []
    for r in rows:
        prov_eid_str = _get_entity_trait(conn, r["id"], _T_PROVIDER_EID) or ""
        prov_eid = int(prov_eid_str) if prov_eid_str.isdigit() else None
        prov_name = ""
        if prov_eid:
            prow = conn.execute(
                "SELECT entity FROM official_sites WHERE id=?", (prov_eid,)
            ).fetchone()
            prov_name = prow["entity"] if prow else ""
        result.append({
            "entity_id": r["id"],
            "model_name": r["entity"],
            "model_id": _get_entity_trait(conn, r["id"], _T_MODEL_ID) or "",
            "is_free": _get_entity_trait(conn, r["id"], _T_IS_FREE) or "0",
            "provider_entity_id": prov_eid,
            "provider_name": prov_name,
        })
    conn.close()
    return result


def _db_get_model(entity_id):
    """按模型实体 ID 查询单个模型的完整信息（含 provider 的 base_url / api_key）。

    返回 dict 或 None。
    """
    conn = get_conn()
    row = conn.execute(
        "SELECT id, entity FROM official_sites WHERE id=?", (entity_id,)
    ).fetchone()
    if not row:
        conn.close()
        return None
    model_id = _get_entity_trait(conn, entity_id, _T_MODEL_ID) or ""
    prov_eid_str = _get_entity_trait(conn, entity_id, _T_PROVIDER_EID) or ""
    prov_eid = int(prov_eid_str) if prov_eid_str.isdigit() else None
    is_free = _get_entity_trait(conn, entity_id, _T_IS_FREE) or "0"
    prov_name = ""
    base_url = ""
    api_key = ""
    if prov_eid:
        prow = conn.execute(
            "SELECT entity FROM official_sites WHERE id=?", (prov_eid,)
        ).fetchone()
        prov_name = prow["entity"] if prow else ""
        base_url = _get_entity_trait(conn, prov_eid, _T_BASE_URL) or ""
        api_key = _get_api_key(conn, prov_eid) or ""
    conn.close()
    return {
        "entity_id": entity_id,
        "model_name": row["entity"],
        "model_id": model_id,
        "is_free": is_free,
        "provider_entity_id": prov_eid,
        "provider_name": prov_name,
        "base_url": base_url,
        "api_key": api_key,
    }


# -----------------------------------------------------------------------
# active 状态（config.json 仅存一个字段）
# -----------------------------------------------------------------------

def _load_active():
    """读取 config.json 中的 active（模型实体 ID 字符串）。"""
    try:
        with open(CONFIG_PATH, encoding="utf-8") as f:
            data = json.load(f)
        a = data.get("active")
        if isinstance(a, str) and a:
            return a
    except (FileNotFoundError, ValueError):
        pass
    return ""


def _save_active(active_str):
    """将 active 写回 config.json（保留其他字段不变）。"""
    try:
        with open(CONFIG_PATH, encoding="utf-8") as f:
            data = json.load(f)
    except (FileNotFoundError, ValueError):
        data = {}
    data["active"] = active_str
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")


# -----------------------------------------------------------------------
# 对外接口
# -----------------------------------------------------------------------

def _resolve(model_entity_id=None):
    """返回 (base_url, api_key, model_id)。

    优先级：环境变量 > 指定 model_entity_id > config.json active > 第一个模型。
    """
    # 1. 环境变量优先
    env_key = os.environ.get(ENV_API_KEY)
    if env_key:
        base = os.environ.get(ENV_BASE_URL) or DEFAULT_BASE_URL
        mid = os.environ.get(ENV_MODEL) or DEFAULT_MODEL
        return base.rstrip("/"), env_key, mid

    # 2. 指定模型 or active
    target_eid = model_entity_id
    if not target_eid:
        active = _load_active()
        if active.isdigit():
            target_eid = int(active)

    if target_eid:
        m = _db_get_model(target_eid)
        if m and m["api_key"]:
            return (
                (m["base_url"] or DEFAULT_BASE_URL).rstrip("/"),
                m["api_key"],
                m["model_id"] or DEFAULT_MODEL,
            )

    # 3. 回退到第一个有 key 的 provider 的第一个模型
    models = _db_list_models()
    for m in models:
        if m["provider_entity_id"]:
            prov = _db_get_model(m["provider_entity_id"])  # provider has base_url/api_key
            # Actually provider is not a model, let's get provider directly
            pass
    # 简化：取第一个模型，查其 provider
    if models:
        m = models[0]
        if m["provider_entity_id"]:
            conn = get_conn()
            base_url = _get_entity_trait(conn, m["provider_entity_id"], _T_BASE_URL) or ""
            api_key = _get_api_key(conn, m["provider_entity_id"]) or ""
            conn.close()
            if api_key:
                return base_url.rstrip("/"), api_key, m["model_id"] or DEFAULT_MODEL

    return DEFAULT_BASE_URL, "", DEFAULT_MODEL


def _resolve_provider(model_entity_id=None):
    """同 _resolve，但额外返回 provider_name。

    返回 (base_url, api_key, model_id, provider_name)。
    """
    # 1. 环境变量优先
    env_key = os.environ.get(ENV_API_KEY)
    if env_key:
        base = os.environ.get(ENV_BASE_URL) or DEFAULT_BASE_URL
        mid = os.environ.get(ENV_MODEL) or DEFAULT_MODEL
        return base.rstrip("/"), env_key, mid, "环境变量"

    # 2. 指定模型 or active
    target_eid = model_entity_id
    if not target_eid:
        active = _load_active()
        if active.isdigit():
            target_eid = int(active)

    if target_eid:
        m = _db_get_model(target_eid)
        if m and m["api_key"]:
            return (
                (m["base_url"] or DEFAULT_BASE_URL).rstrip("/"),
                m["api_key"],
                m["model_id"] or DEFAULT_MODEL,
                m["provider_name"] or "",
            )

    # 3. 回退
    models = _db_list_models()
    if models:
        m = models[0]
        if m["provider_entity_id"]:
            conn = get_conn()
            base_url = _get_entity_trait(conn, m["provider_entity_id"], _T_BASE_URL) or ""
            api_key = _get_api_key(conn, m["provider_entity_id"]) or ""
            conn.close()
            if api_key:
                return base_url.rstrip("/"), api_key, m["model_id"] or DEFAULT_MODEL, m["provider_name"] or ""

    return DEFAULT_BASE_URL, "", DEFAULT_MODEL, ""


def is_configured() -> bool:
    """是否已配置可用的 LLM。"""
    if os.environ.get(ENV_API_KEY):
        return True
    for p in _db_list_providers():
        if (p.get("api_key") or "").strip():
            return True
    return False


def list_models():
    """返回前端可用的模型列表。

    格式：[{"provider": "硅基流动", "provider_id": "57", "model_id": "Qwen/...",
            "model_name": "Qwen2.5-7B（免费）", "key": "69", "active": True/False}, ...]
    key = 模型实体 ID（字符串），前端切换/请求时使用。
    """
    active = _load_active()
    result = []
    for m in _db_list_models():
        eid_str = str(m["entity_id"])
        result.append({
            "provider": m["provider_name"],
            "provider_id": str(m["provider_entity_id"] or ""),
            "model_id": m["model_id"],
            "model_name": m["model_name"],
            "is_free": m["is_free"] == "1",
            "key": eid_str,
            "active": eid_str == active,
        })
    return result


def get_active():
    """返回当前激活模型的描述 dict，供前端显示。"""
    base, key, model_id, prov_name = _resolve_provider()
    active = _load_active()
    # 查模型显示名
    model_name = ""
    if active.isdigit():
        m = _db_get_model(int(active))
        if m:
            model_name = m["model_name"]
    return {
        "provider": prov_name,
        "model": model_id,
        "model_name": model_name,
        "base_url": base,
        "has_key": bool(key),
        "entity_id": active,
    }


def set_active(key_str):
    """切换当前激活模型。key_str = 模型实体 ID（字符串，如 "69"）。"""
    if not key_str or not key_str.isdigit():
        raise ValueError("格式应为模型实体 ID（数字），得到：%s" % key_str)
    eid = int(key_str)
    m = _db_get_model(eid)
    if not m:
        raise ValueError("未找到模型实体：id=%s" % key_str)
    if not m["model_id"]:
        raise ValueError("该实体缺少 model_id 性状：id=%s" % key_str)
    _save_active(key_str)


# -----------------------------------------------------------------------
# LLM 调用
# -----------------------------------------------------------------------

def chat(messages, model=None, temperature=0.3, max_tokens=2048, timeout=60):
    """调用 OpenAI 兼容的 chat/completions（非流式）。

    messages: [{"role": "system"/"user"/"assistant", "content": "..."}, ...]
    返回模型生成的文本（已 strip）。未配置时抛出 RuntimeError。
    """
    base, key, default_model = _resolve()
    if not key:
        raise RuntimeError("LLM 未配置：缺少环境变量 %s 或 DB 中的 api_key 性状" % ENV_API_KEY)
    model = model or default_model
    url = base + "/chat/completions"
    payload = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": False,
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": "Bearer " + key,
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "ignore")[:300]
        raise RuntimeError("LLM 接口返回错误 %s: %s" % (e.code, body)) from e
    except Exception as e:  # noqa: BLE001
        raise RuntimeError("LLM 调用失败：%s" % e) from e
    try:
        msg = data["choices"][0]["message"]
        content = (msg.get("content") or "").strip()
        if not content:
            content = (msg.get("reasoning_content") or "").strip()
        return content
    except (KeyError, IndexError, TypeError) as e:
        raise RuntimeError("LLM 返回格式异常：%s" % data) from e


def stream_chat(messages, model=None, temperature=0.3, max_tokens=2048, timeout=90):
    """流式调用 OpenAI 兼容的 chat/completions。

    逐块 yield ``(kind, text)`` 二元组：
      - kind == "answer"   模型正文（最终回答）
      - kind == "thinking" 推理过程（推理模型才会出现）
    未配置时抛出 RuntimeError。用标准库 urllib 解析 SSE（data: 行）。
    """
    base, key, default_model = _resolve()
    if not key:
        raise RuntimeError("LLM 未配置：缺少环境变量 %s 或 DB 中的 api_key 性状" % ENV_API_KEY)
    model = model or default_model
    url = base + "/chat/completions"
    payload = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": True,
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": "Bearer " + key,
            "Content-Type": "application/json",
        },
    )
    try:
        resp = urllib.request.urlopen(req, timeout=timeout)
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "ignore")[:300]
        raise RuntimeError("LLM 接口返回错误 %s: %s" % (e.code, body)) from e
    except Exception as e:  # noqa: BLE001
        raise RuntimeError("LLM 调用失败：%s" % e) from e

    for raw in resp:
        line = raw.decode("utf-8", "ignore")
        if not line.startswith("data:"):
            continue
        data = line[5:].lstrip()
        if not data or data == "[DONE]":
            continue
        try:
            obj = json.loads(data)
        except ValueError:
            continue
        try:
            delta = obj["choices"][0]["delta"]
        except (KeyError, IndexError, TypeError):
            continue
        rc = delta.get("reasoning_content") or ""
        if rc:
            yield ("thinking", rc)
        ct = delta.get("content") or ""
        if ct:
            yield ("answer", ct)
