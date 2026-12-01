"""B站视频元数据采集（依据「爬虫采集分析技能包」02-B站 的公开元数据路径）。

特点：
- 无需登录 Cookie（不依赖 SESSDATA）。
- 使用公开搜索 API `x/web-interface/search/type`，自动从首页获取 buvid3 cookie 缓解风控。
- 返回视频元数据：bvid / 标题 / UP主 / 播放量 / 时长(秒) / 发布时间 / 链接。

注意：若运行环境 IP 被 B站风控（返回验证码 HTML 而非 JSON），会抛出
BilibiliBlocked；此时可在支持浏览器的环境改用 CDP 方式（技能包 03）。
"""
import re

import requests

SEARCH_API = "https://api.bilibili.com/x/web-interface/search/type"
HOME = "https://www.bilibili.com"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")


class BilibiliError(Exception):
    """通用采集错误。"""


class BilibiliBlocked(BilibiliError):
    """被风控（返回非 JSON 验证码页）。"""


def _session():
    s = requests.Session()
    s.headers.update({"User-Agent": UA, "Referer": HOME})
    try:
        s.get(HOME, timeout=10)  # 拿 buvid3 等 cookie，缓解风控
    except requests.RequestException:
        pass
    return s


_TAG_RE = re.compile(r"<[^>]+>")


def _strip_tags(s):
    return _TAG_RE.sub("", s or "").strip()


def parse_duration(value):
    """duration 可能是 int 秒 或 'MM:SS' / 'HH:MM:SS' 字符串。"""
    if isinstance(value, (int, float)):
        return int(value)
    if isinstance(value, str):
        parts = value.split(":")
        try:
            if len(parts) == 2:
                return int(parts[0]) * 60 + int(parts[1])
            if len(parts) == 3:
                return int(parts[0]) * 3600 + int(parts[1]) * 60 + int(parts[2])
        except ValueError:
            return 0
    return 0


def search_videos(keyword, page=1, order="click", page_size=20, timeout=15):
    """公开搜索 API 取视频元数据列表。

    order: click(播放最多) | pubdate(最新) | dm(弹幕) | stow(收藏)
    返回 list[dict]：bvid,title,author,mid,play,duration,pubdate,url
    """
    s = _session()
    params = {
        "search_type": "video",
        "keyword": keyword,
        "page": page,
        "order": order,
        "page_size": page_size,
    }
    try:
        r = s.get(SEARCH_API, params=params, timeout=timeout)
    except requests.RequestException as e:
        raise BilibiliError(f"请求失败：{e}")
    if "json" not in (r.headers.get("Content-Type") or "").lower():
        raise BilibiliBlocked(
            "B站返回了非 JSON 响应（疑似风控验证码页）。当前网络环境可能被拦截；"
            "可改用 CDP 浏览器采集（技能包 03），或换网络后重试。"
        )
    try:
        data = r.json()
    except ValueError:
        raise BilibiliBlocked("响应不是合法 JSON（疑似风控）。")
    if data.get("code") != 0:
        msg = data.get("message") or f"code={data.get('code')}"
        if data.get("code") in (-412, -509, -799, -404):
            raise BilibiliBlocked(f"B站风控/限流：{msg}")
        raise BilibiliError(f"API 错误：{msg}")
    items = (data.get("data") or {}).get("result") or []
    out = []
    for it in items:
        if not isinstance(it, dict):
            continue
        bvid = it.get("bvid") or ""
        if not bvid:
            continue
        out.append({
            "bvid": bvid,
            "title": _strip_tags(it.get("title", "")),
            "author": it.get("author", "") or "",
            "mid": it.get("mid"),
            "play": int(it.get("play") or it.get("view") or 0),
            "duration": parse_duration(it.get("duration")),
            "pubdate": int(it.get("pubdate") or it.get("senddate") or 0),
            "url": f"https://www.bilibili.com/video/{bvid}",
        })
    return out
