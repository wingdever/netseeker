"""引导区驱动：网络调研 -> 结构化 -> imports/pending_llm_api.csv。

流程（由 agent 驱动，用户确认）：
  1) build  ：把「免费大语言模型 API」调研结果结构化，写入引导区 CSV（单一文件，
             含 type 列区分目标表：official_sites / categories / traits /
             entity_traits / free_products / category_relations / entity_aliases）。
  2) 用户审阅 imports/pending_llm_api.csv（可删除不想要的行）。
  3) apply  ：把 CSV 中确认的行写入结构化库（official_sites / categories / traits /
             entity_traits / free_products / category_relations / entity_aliases）。
             外键（实体/类目/性状名）自动解析为 id，缺失项自动新建；已存在则跳过。

数据来源：2026-07-23 的免费 LLM API 网络调研（见 docs/free-llm-api.md）。
"""
import os
import csv as _csv
import json
import argparse

from core import db
from core.import_csv import _resolve_one          # 复用：显示名 -> id（可建缺失）

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PENDING = os.path.join(ROOT_DIR, "imports", "pending_llm_api.csv")

# CSV 列（联合）：type 决定其余哪些列生效
COLUMNS = ["type", "entity", "domains", "org", "intro", "note",
           "category", "description", "trait", "metric",
           "name", "free_note", "url",
           "parent", "child", "alias", "relation_type"]


# ---------------------------------------------------------------------------
# 结构化数据（来自网络调研，已抽取为 实体/类目/性状/关联）
# ---------------------------------------------------------------------------
CATEGORIES = [
    ("大语言模型API", "提供大语言模型推理接口的厂商 / 平台总类"),
    ("免费大模型API", "提供免费额度的 LLM API 子类"),
    ("国内免费API", "国内直连、无需翻墙的免费 LLM API"),
    ("海外免费API", "海外 LLM API（通常需翻墙）"),
    ("聚合平台", "一个 key 通用多家模型的平台"),
    ("模型厂商", "自研模型的厂商"),
]

TRAITS = [
    ("免费额度", "免费档额度 / 政策"),
    ("是否OpenAI兼容", "是否兼容 OpenAI 接口（可直接换 base_url 调用）"),
    ("是否需要翻墙", "国内是否可直接访问"),
    ("代表模型", "该厂商提供的代表模型"),
    ("中文能力", "中文理解与生成能力"),
    ("速度", "推理速度"),
    ("上下文长度", "支持的最大上下文"),
]

# 厂商 -> 元信息 + 性状 + 免费说明
VENDORS = [
    {
        "entity": "硅基流动", "domains": ["siliconflow.cn", "siliconflow.com"],
        "org": "硅基流动（SiliconFlow）",
        "intro": "国内大模型聚合平台，一个 key 通用 Qwen/DeepSeek/GLM/Llama 等几十款开源模型，部分小模型永久免费。",
        "free": "注册送额度；Qwen2.5-7B 等小模型永久免费",
        "aliases": ["SiliconFlow"],
        "traits": {"是否OpenAI兼容": "是", "是否需要翻墙": "否",
                   "免费额度": "注册送额度+部分小模型永久免费",
                   "代表模型": "Qwen/DeepSeek/GLM/Llama", "中文能力": "强", "速度": "快"},
    },
    {
        "entity": "智谱", "domains": ["open.bigmodel.cn", "zhipuai.cn"],
        "org": "北京智谱华章科技",
        "intro": "国产大模型厂商，GLM 系列；GLM-4-Flash 永久免费。",
        "free": "GLM-4-Flash 永久免费",
        "aliases": ["Zhipu", "智谱AI"],
        "traits": {"是否OpenAI兼容": "是", "是否需要翻墙": "否",
                   "免费额度": "GLM-4-Flash 永久免费",
                   "代表模型": "GLM-4-Flash/GLM-4", "中文能力": "强", "速度": "中"},
    },
    {
        "entity": "DeepSeek", "domains": ["platform.deepseek.com", "deepseek.com"],
        "org": "深度求索",
        "intro": "国产大模型厂商，代码与推理能力强，性价比高。",
        "free": "新注册送体验额度",
        "aliases": ["深度求索"],
        "traits": {"是否OpenAI兼容": "是", "是否需要翻墙": "否",
                   "免费额度": "新号送额度",
                   "代表模型": "deepseek-chat/deepseek-reasoner", "中文能力": "强", "速度": "中"},
    },
    {
        "entity": "阿里通义", "domains": ["bailian.console.aliyun.com", "aliyun.com"],
        "org": "阿里巴巴",
        "intro": "阿里云百炼平台，Qwen 系列模型（通义千问）。",
        "free": "每模型 100 万 tokens / 180 天",
        "aliases": ["阿里云百炼", "通义千问", "Qwen", "Alibaba"],
        "traits": {"是否OpenAI兼容": "是", "是否需要翻墙": "否",
                   "免费额度": "每模型100万tokens(180天)",
                   "代表模型": "Qwen-Turbo/Plus/Max", "中文能力": "强", "速度": "中"},
    },
    {
        "entity": "字节火山引擎", "domains": ["volcengine.com"],
        "org": "字节跳动",
        "intro": "火山引擎方舟平台，豆包（Doubao）系列模型。",
        "free": "每模型 50 万 tokens",
        "aliases": ["火山方舟", "豆包", "Volcengine"],
        "traits": {"是否OpenAI兼容": "是", "是否需要翻墙": "否",
                   "免费额度": "每模型50万tokens",
                   "代表模型": "Doubao-pro", "中文能力": "强", "速度": "快"},
    },
    {
        "entity": "腾讯混元", "domains": ["cloud.tencent.com"],
        "org": "腾讯",
        "intro": "腾讯混元大模型，Hunyuan-lite 永久免费。",
        "free": "Hunyuan-lite 永久免费",
        "aliases": ["混元", "Hunyuan", "Tencent"],
        "traits": {"是否OpenAI兼容": "是", "是否需要翻墙": "否",
                   "免费额度": "Hunyuan-lite 永久免费",
                   "代表模型": "Hunyuan-lite/Turbo", "中文能力": "强", "速度": "中"},
    },
    {
        "entity": "月之暗面 Kimi", "domains": ["platform.moonshot.cn", "kimi.moonshot.cn"],
        "org": "月之暗面",
        "intro": "Kimi 对话与开放平台，长上下文。",
        "free": "注册送 15 元额度",
        "aliases": ["Kimi", "Moonshot"],
        "traits": {"是否OpenAI兼容": "是", "是否需要翻墙": "否",
                   "免费额度": "注册送15元额度",
                   "代表模型": "moonshot-v1-8k/32k", "中文能力": "强", "速度": "中",
                   "上下文长度": "长"},
    },
    {
        "entity": "百度千帆", "domains": ["cloud.baidu.com"],
        "org": "百度",
        "intro": "百度智能云千帆平台，文心（ERNIE）系列。",
        "free": "ERNIE-Speed / ERNIE-Lite 免费",
        "aliases": ["文心一言", "千帆", "ERNIE", "Baidu"],
        "traits": {"是否OpenAI兼容": "是", "是否需要翻墙": "否",
                   "免费额度": "部分模型免费(ERNIE-Speed/Lite)",
                   "代表模型": "ERNIE-Speed/Lite", "中文能力": "强", "速度": "中"},
    },
    {
        "entity": "Groq", "domains": ["groq.com", "console.groq.com"],
        "org": "Groq",
        "intro": "极速推理平台，Llama/Mixtral 等开源模型。",
        "free": "免费档（速率限制）",
        "aliases": [],
        "traits": {"是否OpenAI兼容": "是", "是否需要翻墙": "是",
                   "免费额度": "免费档(限速)",
                   "代表模型": "Llama-3.3-70B/Mixtral", "中文能力": "中", "速度": "极快"},
    },
    {
        "entity": "OpenRouter", "domains": ["openrouter.ai"],
        "org": "OpenRouter",
        "intro": "聚合平台，一个 key 通用数百模型，含 :free 免费模型，无需信用卡。",
        "free": "含 :free 免费模型",
        "aliases": [],
        "traits": {"是否OpenAI兼容": "是", "是否需要翻墙": "是",
                   "免费额度": "含免费模型(:free)",
                   "代表模型": "多模型", "中文能力": "中", "速度": "中"},
    },
    {
        "entity": "Google Gemini", "domains": ["ai.google.dev", "aistudio.google.com"],
        "org": "Google",
        "intro": "Gemini 系列多模态模型，2.5 Flash 免费额度高。",
        "free": "每日较高免费额度",
        "aliases": ["Gemini", "Google AI"],
        "traits": {"是否OpenAI兼容": "需兼容层", "是否需要翻墙": "是",
                   "免费额度": "每日较高免费额度",
                   "代表模型": "Gemini-2.5-Flash", "中文能力": "中", "速度": "中",
                   "上下文长度": "长"},
    },
    {
        "entity": "NVIDIA NIM", "domains": ["build.nvidia.com"],
        "org": "NVIDIA",
        "intro": "NVIDIA 推理微服务，多模型。",
        "free": "注册送 credits",
        "aliases": ["NIM", "NVIDIA"],
        "traits": {"是否OpenAI兼容": "是", "是否需要翻墙": "是",
                   "免费额度": "注册送credits",
                   "代表模型": "Nemotron/Llama", "中文能力": "中", "速度": "快"},
    },
    {
        "entity": "Mistral", "domains": ["mistral.ai", "console.mistral.ai"],
        "org": "Mistral AI",
        "intro": "欧洲模型厂商，mistral 系列。",
        "free": "免费档",
        "aliases": ["Mistral AI"],
        "traits": {"是否OpenAI兼容": "是", "是否需要翻墙": "是",
                   "免费额度": "免费档",
                   "代表模型": "mistral-small", "中文能力": "中", "速度": "中"},
    },
    {
        "entity": "Cerebras", "domains": ["cerebras.ai"],
        "org": "Cerebras",
        "intro": "超快推理，Llama 系列。",
        "free": "免费档",
        "aliases": [],
        "traits": {"是否OpenAI兼容": "是", "是否需要翻墙": "是",
                   "免费额度": "免费档",
                   "代表模型": "Llama", "中文能力": "中", "速度": "极快"},
    },
]

CATEGORY_RELATIONS = [
    ("大语言模型API", "免费大模型API"),
    ("免费大模型API", "国内免费API"),
    ("免费大模型API", "海外免费API"),
    ("大语言模型API", "聚合平台"),
    ("大语言模型API", "模型厂商"),
]


def _row(**kw):
    r = {c: "" for c in COLUMNS}
    r.update(kw)
    return r


def build_pending(path=PENDING):
    rows = []
    for name, desc in CATEGORIES:
        rows.append(_row(type="categories", category=name, description=desc))
    for name, desc in TRAITS:
        rows.append(_row(type="traits", trait=name, description=desc))
    for v in VENDORS:
        rows.append(_row(type="official_sites", entity=v["entity"],
                          domains=json.dumps(v["domains"], ensure_ascii=False),
                          org=v["org"], intro=v["intro"]))
        rows.append(_row(type="free_products", entity=v["entity"],
                          name=v["entity"] + " 免费额度", free_note=v["free"]))
        for a in v.get("aliases", []):
            rows.append(_row(type="entity_aliases", entity=v["entity"], alias=a))
        for t, m in v["traits"].items():
            rows.append(_row(type="entity_traits", entity=v["entity"],
                              trait=t, metric=m))
    for parent, child in CATEGORY_RELATIONS:
        rows.append(_row(type="category_relations", parent=parent, child=child,
                          relation_type="inherit"))
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = _csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        for r in rows:
            w.writerow(r)
    return len(rows)


# ---------------------------------------------------------------------------
# apply：写入结构化库
# ---------------------------------------------------------------------------
def _exists(conn, sql, args):
    return conn.execute(sql, args).fetchone() is not None


def apply_pending(path=PENDING):
    if not os.path.exists(path):
        raise SystemExit("引导区文件不存在：" + path)
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = [dict(r) for r in _csv.DictReader(f)]
    conn = db.base.get_conn()
    report = {"inserted": 0, "exists": 0, "error": 0, "lines": []}

    def note(status, msg):
        report[status if status in ("inserted", "exists", "error") else "error"] += 1
        report["lines"].append({"status": status, "msg": msg})

    for i, r in enumerate(rows, 1):
        t = (r.get("type") or "").strip()
        try:
            if t == "categories":
                name = r["category"].strip()
                rid, will_create, _ = _resolve_one("category", name, False)
                if will_create:
                    db.categories.create_category(name, r.get("description", ""))
                    note("inserted", "类目：" + name)
                else:
                    note("exists", "类目已存在：" + name)
            elif t == "traits":
                name = r["trait"].strip()
                rid, will_create, _ = _resolve_one("trait", name, False)
                if will_create:
                    db.traits.create_trait(name, r.get("description", ""))
                    note("inserted", "性状：" + name)
                else:
                    note("exists", "性状已存在：" + name)
            elif t == "official_sites":
                entity = r["entity"].strip()
                if _exists(conn, "SELECT 1 FROM official_sites WHERE entity=?", (entity,)):
                    note("exists", "实体已存在：" + entity)
                else:
                    doms = []
                    try:
                        doms = json.loads(r.get("domains") or "[]")
                    except Exception:
                        doms = []
                    db.official.set_official_site(
                        entity, doms, r.get("note", "") or "",
                        r.get("org", "") or "", r.get("intro", "") or "")
                    note("inserted", "实体：" + entity)
            elif t == "free_products":
                eid, _, _ = _resolve_one("entity", r["entity"].strip(), True)
                name = r["name"].strip()
                if _exists(conn, "SELECT 1 FROM free_products WHERE entity_id=? AND name=?",
                          (eid, name)):
                    note("exists", "免费产品已存在：" + name)
                else:
                    db.products.set_free_product(0, name, eid,
                                                 r.get("free_note", "") or "",
                                                 r.get("url", "") or "")
                    note("inserted", "免费产品：" + name)
            elif t == "entity_traits":
                eid, _, _ = _resolve_one("entity", r["entity"].strip(), True)
                tid, _, _ = _resolve_one("trait", r["trait"].strip(), True)
                if _exists(conn, "SELECT 1 FROM entity_traits WHERE entity_id=? AND trait_id=?",
                          (eid, tid)):
                    note("exists", "实体性状已存在：" + r["entity"] + "/" + r["trait"])
                else:
                    db.traits.add_entity_trait(eid, tid, r.get("metric", "") or "")
                    note("inserted", "实体性状：" + r["entity"] + "/" + r["trait"])
            elif t == "category_relations":
                pid, _, _ = _resolve_one("category", r["parent"].strip(), True)
                cid, _, _ = _resolve_one("category", r["child"].strip(), True)
                rel = r.get("relation_type") or "inherit"
                if _exists(conn, "SELECT 1 FROM category_relations WHERE parent_id=? AND child_id=? AND relation_type=?",
                          (pid, cid, rel)):
                    note("exists", "类目关系已存在：" + r["parent"] + "->" + r["child"])
                else:
                    db.categories.add_category_relation(pid, cid, rel)
                    note("inserted", "类目关系：" + r["parent"] + "->" + r["child"])
            elif t == "entity_aliases":
                eid, _, _ = _resolve_one("entity", r["entity"].strip(), True)
                alias = r["alias"].strip()
                if _exists(conn, "SELECT 1 FROM entity_aliases WHERE entity_id=? AND alias=?",
                          (eid, alias)):
                    note("exists", "别名已存在：" + alias)
                else:
                    db.aliases.set_alias(eid, alias)
                    note("inserted", "别名：" + alias)
            else:
                note("error", "未知 type：" + t)
        except Exception as e:  # noqa: BLE001
            note("error", "行 %d 失败：%s" % (i, str(e)[:160]))
    conn.close()
    return report


def preview(path=PENDING):
    if not os.path.exists(path):
        print("引导区文件不存在：" + path)
        return
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = [dict(r) for r in _csv.DictReader(f)]
    from collections import Counter
    c = Counter((r.get("type") or "").strip() for r in rows)
    print("引导区 %s 共 %d 行：" % (path, len(rows)))
    for k, v in c.items():
        print("  %-18s %d" % (k, v))


def main():
    ap = argparse.ArgumentParser(description="免费 LLM API 引导区驱动")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("build", help="把调研结构化为引导区 CSV")
    sub.add_parser("preview", help="预览引导区行数统计")
    sub.add_parser("apply", help="把确认后的引导区写入结构化库")
    args = ap.parse_args()
    if args.cmd == "build":
        n = build_pending()
        print("已生成引导区：%s（%d 行）" % (PENDING, n))
    elif args.cmd == "preview":
        preview()
    elif args.cmd == "apply":
        rep = apply_pending()
        print("导入完成：新增 %d，已存在 %d，失败 %d" %
              (rep["inserted"], rep["exists"], rep["error"]))
        for ln in rep["lines"]:
            if ln["status"] == "error":
                print("  ⚠", ln["msg"])


if __name__ == "__main__":
    main()
