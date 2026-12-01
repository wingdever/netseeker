"""文档摘要。

默认「抽取式」：字符 n-gram TF-IDF 给句子打分，取 top-K 句拼成摘要（离线、零依赖）。
可切换「LLM」：走 OpenAI 兼容接口，通过环境变量配置（不配置则永远走抽取式）：

  NETSEEKER_LLM_API_KEY   必填（配置了才启用 LLM 摘要）
  NETSEEKER_LLM_BASE_URL  默认 https://api.openai.com/v1
  NETSEEKER_LLM_MODEL     默认 gpt-4o-mini
"""
import math
import os
import re

import requests


def _tokenize(s):
    s = "".join(ch for ch in s if ch.isalnum() or "一" <= ch <= "鿿")
    grams = set()
    for i in range(len(s)):
        grams.add(s[i])
        if i + 1 < len(s):
            grams.add(s[i:i + 2])
        if i + 2 < len(s):
            grams.add(s[i:i + 3])
    return grams


def _split_sentences(text):
    parts = re.split(r"[。！？!?\n]+", text or "")
    return [p.strip() for p in parts if len(p.strip()) > 4]


def _extractive(content, topic="", k=3):
    sents = _split_sentences(content)
    if not sents:
        return (content or "").strip()[:500]
    if len(sents) <= k:
        return " ".join(sents)
    docs = [_tokenize(s) for s in sents]
    vocab = {}
    for d in docs:
        for t in d:
            vocab[t] = vocab.get(t, 0) + 1
    n = len(docs)
    idf = {t: math.log((n + 1) / (c + 1)) + 1.0 for t, c in vocab.items()}
    topic_toks = _tokenize(topic)
    tv = {t: idf.get(t, 0.0) for t in topic_toks}
    scored = []
    for s, d in zip(sents, docs):
        tf = {}
        for t in d:
            tf[t] = tf.get(t, 0) + 1
        score = 0.0
        for t, f in tf.items():
            w = f * idf.get(t, 0.0)
            if t in tv:           # 与主题重叠的句子加权
                w *= 2.0
            score += w
        scored.append(score)
    order = sorted(range(len(sents)), key=lambda i: scored[i], reverse=True)[:k]
    order.sort()                  # 保持原文顺序
    return " ".join(sents[i] for i in order)


def _llm_summarize(content, topic=""):
    key = os.environ.get("NETSEEKER_LLM_API_KEY")
    if not key:
        return None
    base = os.environ.get("NETSEEKER_LLM_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    model = os.environ.get("NETSEEKER_LLM_MODEL", "gpt-4o-mini")
    sys_prompt = (
        "你是一个网页内容摘要助手。请用简洁的中文总结给定网页正文，"
        "聚焦主题，输出 3-5 条要点（用换行分隔）。不要编造正文里没有的信息。"
    )
    user_prompt = f"主题：{topic}\n\n网页正文：\n{content[:6000]}"
    try:
        resp = requests.post(
            f"{base}/chat/completions",
            headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
            json={
                "model": model,
                "messages": [
                    {"role": "system", "content": sys_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                "temperature": 0.2,
            },
            timeout=60,
        )
        resp.raise_for_status()
        data = resp.json()
        return data["choices"][0]["message"]["content"].strip()
    except Exception:  # noqa: BLE001
        return None


def summarize(content, topic="", method="auto"):
    """method: 'auto'（有 LLM 配置则优先，否则抽取式）| 'extractive' | 'llm'。"""
    content = (content or "").strip()
    if not content:
        return ""
    if method in ("auto", "llm"):
        s = _llm_summarize(content, topic)
        if s:
            return s
    return _extractive(content, topic)
