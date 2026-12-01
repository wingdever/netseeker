"""Web search abstraction. Default provider: Bing HTML (no API key needed).

The search layer is intentionally pluggable: implement the same `search(query,
num)` signature for DuckDuckGo / Google / a paid API and switch via SEARCH_PROVIDER.
Bing and Google are blocked from some networks; DuckDuckGo may be reachable
instead. The UI/workflow stay identical.
"""
import os
from urllib.parse import quote

import requests
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}


def search_bing(query, num=8):
    url = "https://www.bing.com/search?q=" + quote(query) + "&count=" + str(num)
    try:
        resp = requests.get(url, headers=HEADERS, timeout=15)
        resp.raise_for_status()
    except Exception:
        return []
    soup = BeautifulSoup(resp.text, "html.parser")
    results = []
    for li in soup.select("li.b_algo"):
        h2 = li.find("h2")
        if not h2:
            continue
        a = h2.find("a")
        if not a or not a.get("href"):
            continue
        link = a["href"]
        if not link.startswith("http"):
            continue
        title = a.get_text(strip=True)
        caption = li.find("p")
        snippet = caption.get_text(strip=True) if caption else ""
        results.append({"url": link, "title": title, "snippet": snippet})
        if len(results) >= num:
            break
    return results


_PROVIDERS = {
    "bing": search_bing,
}


def search(query, num=8, provider=None):
    provider = provider or os.environ.get("SEARCH_PROVIDER", "bing")
    fn = _PROVIDERS.get(provider, search_bing)
    try:
        return fn(query, num)
    except Exception:
        return []
