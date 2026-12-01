"""会话台（对话式知识库问答）的检索与回答编排。

- ``retrieve(q)``：跨结构化库（厂商实体 / 性状 / 免费额度 / 别名 / 类目）与文档库做
  关键词检索，返回带相关度评分的匹配条目。
- ``answer_query(q)``：先检索，若已配置 LLM（见 core.llm）则用模型基于检索结果生成
  自然语言回答；否则降级为“检索直答”。两种方式都返回前端所需的
  ``{answer, matches}`` 结构。
"""
import re

from core import db, llm

# 中文/英文常见停用词，检索时忽略
_STOP = {
    "的", "了", "是", "在", "有", "和", "与", "或", "及", "也", "都", "就", "而",
    "哪些", "什么", "怎么", "如何", "吗", "呢", "请", "问", "我", "你", "它", "他",
    "这", "那", "个", "些", "为", "对", "到", "从", "能", "可", "否", "是否",
    "一个", "多少", "多少钱", "价格", "收费", "费用", "查询", "了解", "一下", "关于",
    "有没有", "是什么", "告诉我", "帮我", "看看", "信息", "资料",
}


def _tokenize(text):
    text = (text or "").lower()
    toks = re.findall(r"[a-z0-9]{2,}", text)
    for run in re.findall(r"[一-鿿]+", text):
        if len(run) == 1:
            toks.append(run)
        else:
            for i in range(len(run) - 1):
                toks.append(run[i:i + 2])
    return [t for t in toks if t not in _STOP]


def _score(text, tokens):
    if not tokens:
        return 0
    low = (text or "").lower()
    return sum(1 for t in tokens if t in low)


def retrieve(q, top=12):
    """返回与查询相关的知识条目列表，按相关度降序。"""
    conn = db.base.get_conn()
    tokens = _tokenize(q)
    cands = []

    for eid, entity, org, intro, note, domains in conn.execute(
        "SELECT id, entity, org, intro, note, domains FROM official_sites"
    ):
        text = " ".join(x for x in (entity, org, intro, note) if x)
        link = (domains or "").split(",")[0].strip() if domains else ""
        cands.append(("厂商实体", entity, link, (intro or note or "")[:200], text))

    for entity, tname, metric, domains in conn.execute(
        """SELECT os.entity, t.name, et.metric, os.domains
           FROM entity_traits et
           JOIN official_sites os ON et.entity_id=os.id
           JOIN traits t ON et.trait_id=t.id"""
    ):
        snippet = "%s：%s" % (tname, metric or "")
        text = " ".join([entity, tname, metric or ""])
        link = (domains or "").split(",")[0].strip() if domains else ""
        cands.append(("性状", "%s · %s" % (entity, tname), link, snippet, text))

    for entity, fpname, free_note, url, domains in conn.execute(
        """SELECT os.entity, fp.name, fp.free_note, fp.url, os.domains
           FROM free_products fp
           JOIN official_sites os ON fp.entity_id=os.id"""
    ):
        snippet = (free_note or "")[:200]
        text = " ".join([entity, fpname or "", free_note or ""])
        link = url or ((domains or "").split(",")[0].strip() if domains else "")
        cands.append(("免费额度", "%s · %s" % (entity, fpname or "免费政策"), link, snippet, text))

    for entity, alias in conn.execute(
        """SELECT os.entity, ea.alias FROM entity_aliases ea
           JOIN official_sites os ON ea.entity_id=os.id"""
    ):
        text = entity + " " + alias
        cands.append(("别名", "%s ⇄ %s" % (entity, alias), "", "%s 的别名：%s" % (entity, alias), text))

    for did, title, content, url, domain in conn.execute(
        "SELECT id, title, content, url, domain FROM documents"
    ):
        for sent in (content or "").split("\n"):
            sent = sent.strip()
            if len(sent) < 8:
                continue
            cands.append(("文档", title, url or "", sent[:200], sent))

    conn.close()

    scored = []
    for source, title, link, snippet, text in cands:
        sc = _score(text, tokens)
        if sc > 0:
            scored.append((sc, source, title, link, snippet))
    scored.sort(key=lambda x: x[0], reverse=True)

    out, seen = [], set()
    for sc, source, title, link, snippet in scored:
        key = (source, title, snippet[:40])
        if key in seen:
            continue
        seen.add(key)
        out.append({"source": source, "title": title, "link": link or "", "snippet": snippet})
        if len(out) >= top:
            break
    return out


def _fallback_answer(q, matches):
    lines = ["根据知识库检索，以下是与「%s」相关的信息：" % q, ""]
    for i, m in enumerate(matches[:8], 1):
        lines.append("%d. 【%s】%s" % (i, m["source"], m["title"]))
        if m["snippet"]:
            lines.append("   %s" % m["snippet"])
    lines.append("")
    lines.append("（当前未配置 LLM，以上为“检索直答”。配置 NETSEEKER_LLM_API_KEY "
                 "后将由模型生成自然语言回答。）")
    return "\n".join(lines)


def answer_query(q, top=12, llm_top=12):
    """检索 + 生成：返回 {answer, matches, llm}。"""
    matches = retrieve(q, top=top)
    if not matches:
        return {
            "answer": "知识库中未找到与「%s」相关的信息。可尝试更具体的关键词，"
                      "或在实体 / 类目 / 性状视图中补充数据。" % q,
            "matches": [],
            "llm": False,
        }

    if llm.is_configured():
        try:
            ctx = "\n".join(
                "[%d] (%s) %s：%s" % (i + 1, m["source"], m["title"], m["snippet"])
                for i, m in enumerate(matches[:llm_top])
            )
            sys_p = (
                "你是 NetSeeker 知识库的问答助手。只能依据下面提供的“知识库检索结果”回答用户问题，"
                "用简体中文、条理清晰地作答；若检索结果不足以回答问题，请明确说明“知识库中未提供该信息”，"
                "不要编造事实。可在回答末尾以“来源：”列出引用的条目编号。"
            )
            user_p = "用户问题：%s\n\n知识库检索结果：\n%s" % (q, ctx)
            answer = llm.chat(
                [{"role": "system", "content": sys_p}, {"role": "user", "content": user_p}]
            )
            return {"answer": answer, "matches": matches, "llm": True}
        except Exception as e:  # noqa: BLE001
            fb = _fallback_answer(q, matches)
            return {
                "answer": fb + "\n\n（注：LLM 生成失败，已降级为检索直答：%s）" % e,
                "matches": matches,
                "llm": False,
            }

    return {"answer": _fallback_answer(q, matches), "matches": matches, "llm": False}


def stream_answer(q, top=12, llm_top=12, use_llm=True):
    """流式检索 + 生成：yield 事件 dict（供前端 SSE 消费）。

    参数：
      use_llm: 是否使用 LLM 增强（默认 True，兼容旧代码）

    事件类型：
      {"type":"matches", "matches":[...]}                 检索完成，先发引用条目
      {"type":"delta",  "kind":"thinking"|"answer", "text":"..."}  生成增量
      {"type":"done",   "llm":bool}                       生成结束
      {"type":"error",  "message":"..."}                  异常兜底
    """
    try:
        matches = retrieve(q, top=top)
        yield {"type": "matches", "matches": matches}

        if not matches:
            yield {"type": "delta", "kind": "answer", "text": (
                "知识库中未找到与「%s」相关的信息。可尝试更具体的关键词，"
                "或在实体 / 类目 / 性状视图中补充数据。" % q
            )}
            yield {"type": "done", "llm": False}
            return

        # 新增：只有当 use_llm=True 且 LLM 已配置时才调用 LLM
        if use_llm and llm.is_configured():
            try:
                ctx = "\n".join(
                    "[%d] (%s) %s：%s" % (i + 1, m["source"], m["title"], m["snippet"])
                    for i, m in enumerate(matches[:llm_top])
                )
                sys_p = (
                    '你是 NetSeeker 知识库的问答助手。只能依据下面提供的"知识库检索结果"回答用户问题，'
                    '用简体中文、条理清晰地作答；若检索结果不足以回答问题，请明确说明"知识库中未提供该信息"，'
                    '不要编造事实。可在回答末尾以"来源："列出引用的条目编号。'
                )
                user_p = "用户问题：%s\n\n知识库检索结果：\n%s" % (q, ctx)
                for kind, text in llm.stream_chat(
                    [{"role": "system", "content": sys_p},
                     {"role": "user", "content": user_p}]
                ):
                    if text:
                        yield {"type": "delta", "kind": kind, "text": text}
                yield {"type": "done", "llm": True}
                return
            except Exception as e:  # noqa: BLE001
                fb = _fallback_answer(q, matches)
                yield {"type": "delta", "kind": "answer",
                       "text": fb + "\n\n（注：LLM 生成失败，已降级为检索直答：%s）" % e}
                yield {"type": "done", "llm": False}
                return

        fb = _fallback_answer(q, matches)
        yield {"type": "delta", "kind": "answer", "text": fb}
        yield {"type": "done", "llm": False}
    except Exception as e:  # noqa: BLE001
        yield {"type": "error", "message": str(e)}
