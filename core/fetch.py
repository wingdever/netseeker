"""Fetch a URL, optionally with per-domain stored credentials, and extract clean text."""
from urllib.parse import urlparse

import requests
import trafilatura
from bs4 import BeautifulSoup

from core import db

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}


def domain_of(url):
    try:
        return urlparse(url).netloc
    except Exception:
        return ""


def fetch(url, use_auth=True, timeout=20):
    """Return extracted plain text for a URL, or raise on failure."""
    cookies, headers = ({}, {})
    if use_auth:
        cookies, headers = db.credentials.get_credential(domain_of(url))
    req_headers = dict(HEADERS)
    req_headers.update(headers or {})
    resp = requests.get(url, headers=req_headers, cookies=cookies or {}, timeout=timeout)
    resp.raise_for_status()
    # Decode with detected encoding to avoid mojibake on CJK pages.
    html = resp.content.decode(resp.apparent_encoding or "utf-8", errors="ignore")
    # try structured extraction first
    text = trafilatura.extract(html, url=url, include_comments=False)
    if not text or len(text) < 200:
        soup = BeautifulSoup(html, "html.parser")
        for tag in soup(["script", "style", "nav", "footer", "header", "aside", "form"]):
            tag.decompose()
        text = soup.get_text(separator="\n")
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    return "\n".join(lines)
