"""官网核验 (official-source verification) track.

Determines the official domain(s) for the entity mentioned in a topic, then
searches *within* those domains for the relevant pages and fetches them. The
official text is later fed into the verifier as an "official" source.

Official-domain resolution (combined strategy, per user choice):
  1. Registry first: if a registered entity string appears in the topic, use its
     configured domains.
  2. Auto fallback: search "<topic> 官网" and take the top result's domain as the
     official domain.
The registry is editable in the UI (like credentials).
"""
from urllib.parse import urlparse

from core import db, search, fetch, extract


# Aggregators / encyclopedias / SEO reprint networks must NOT be treated as a
# topic's "official" source. If "<topic> 官网" ranks Baidu Baike or Zhihu
# first (it often does), we must refuse them so the official track doesn't
# pollute verification with third-party content wearing an "official" badge.
_OFFICIAL_BLOCKLIST = {
    "baike.baidu.com", "baidu.com", "zhidao.baidu.com", "wenku.baidu.com",
    "zhihu.com", "wikipedia.org", "wikimedia.org", "wikiwand.com",
    "sogou.com", "so.com", "360.cn", "haosou.com",
    "csdn.net", "jianshu.com", "cnblogs.com", "oschina.net", "iteye.com",
    "douban.com", "weibo.com", "sina.com.cn", "163.com", "sohu.com",
    "qq.com", "gtimg.com", "qcloud.com", "tencent.com",
    "doc88.com", "docin.com", "book118.com", "wenku.baidu.com",
    "getitfree.net", "getitfree.cn", "zhihu.com", "youtube.com",
    "bilibili.com", "toutiao.com", "iqiyi.com", "youku.com",
    "taobao.com", "jd.com", "amazon.com", "w3schools.com", "runoob.com",
}


def _domain_of(url):
    try:
        return urlparse(url).netloc.lower()
    except Exception:
        return ""


def _is_aggregator(domain):
    if not domain:
        return True
    parts = domain.split(".")
    # test every suffix: "baike.baidu.com" -> baike.baidu.com, baidu.com, com
    for i in range(len(parts)):
        if ".".join(parts[i:]) in _OFFICIAL_BLOCKLIST:
            return True
    return False


def resolve_official_domains(topic, auto=True):
    """Return (list_of_domains, method). method in {registry, auto, auto_failed, none}."""
    topic_l = (topic or "").lower().strip()
    # 1) registry (explicit, trusted — never filtered)
    matched = []
    for row in db.official.list_official_sites():
        entity = (row["entity"] or "").lower().strip()
        if entity and entity in topic_l:
            matched.extend(row["domains"])
    if matched:
        seen, out = set(), []
        for d in matched:
            if d and d not in seen:
                seen.add(d)
                out.append(d)
        return out, "registry"
    if not auto:
        return [], "none"
    # 2) auto: search "<topic> 官网" and take the FIRST non-aggregator domain
    #    among the top results (Baike/Zhihu frequently rank #1 — skip them).
    res = search.search(topic + " 官网", num=8)
    if not res:
        return [], "auto_failed"
    for r in res[:6]:
        dom = _domain_of(r["url"])
        if dom and "bing" not in dom and not _is_aggregator(dom):
            return [dom], "auto"
    return [], "auto_failed"


def official_pages(topic, domains, pages_per_domain=2):
    """Search within each official domain for the topic; fetch + extract.

    Returns (items, sources):
      items  - list of {"domain","sentence","kind":"official"}
      sources- list of source metadata dicts (kind="official")
    """
    items, sources = [], []
    for dom in domains:
        q = f"{topic} site:{dom}"
        res = search.search(q, num=pages_per_domain + 3)
        res = [r for r in res if _domain_of(r["url"]) == dom][:pages_per_domain]
        if not res:  # Bing sometimes ignores site:, broaden and filter
            res = [r for r in search.search(topic, num=8) if _domain_of(r["url"]) == dom][:pages_per_domain]
        for r in res:
            try:
                text = fetch.fetch(r["url"], use_auth=True)
                sents = extract.split_sentences(text)[:60]
                for s in sents:
                    items.append({"domain": dom, "sentence": s, "kind": "official"})
                sources.append(
                    {"url": r["url"], "domain": dom, "title": r.get("title", ""),
                     "status": "done", "kind": "official",
                     "sentence_count": len(sents), "error": None, "sentences": sents}
                )
            except Exception as e:  # noqa: BLE001
                sources.append(
                    {"url": r["url"], "domain": dom, "title": r.get("title", ""),
                     "status": "error", "kind": "official", "sentence_count": 0,
                     "error": str(e)[:300], "sentences": []}
                )
    return items, sources
