"""网页爬虫模块：负责URL发现、网页爬取和内容解析"""
import os
import re
import time
from urllib.parse import urljoin, urlparse
from datetime import datetime

import requests
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": "NetSeeker-Crawler/1.0 (+https://github.com/example/netseeker)",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    "Accept-Encoding": "gzip, deflate",
    "Connection": "keep-alive",
}

CRAWL_DELAY = 1
MAX_DEPTH = 3
MAX_PAGES_PER_DOMAIN = 20


class Crawler:
    def __init__(self, delay=CRAWL_DELAY, max_depth=MAX_DEPTH):
        self.delay = delay
        self.max_depth = max_depth
        self.visited = set()
        self.domain_page_count = {}

    def fetch_page(self, url):
        try:
            time.sleep(self.delay)
            response = requests.get(url, headers=HEADERS, timeout=15)
            response.raise_for_status()
            return response.text
        except Exception as e:
            print(f"❌ 爬取失败 {url}: {e}")
            return None

    def extract_links(self, base_url, html):
        links = set()
        try:
            soup = BeautifulSoup(html, "html.parser")
            for a in soup.find_all("a", href=True):
                href = a["href"]
                full_url = urljoin(base_url, href)
                parsed = urlparse(full_url)
                if parsed.scheme in ("http", "https"):
                    clean_url = parsed.scheme + "://" + parsed.netloc + parsed.path
                    links.add(clean_url)
        except Exception as e:
            print(f"❌ 解析链接失败: {e}")
        return links

    def extract_content(self, html):
        try:
            soup = BeautifulSoup(html, "html.parser")
            
            for tag in soup(["script", "style", "nav", "header", "footer", "aside"]):
                tag.decompose()
            
            title = soup.title.string if soup.title else ""
            
            meta_desc = ""
            meta_tag = soup.find("meta", attrs={"name": "description"})
            if meta_tag:
                meta_desc = meta_tag.get("content", "")
            
            content = soup.get_text(separator="\n", strip=True)
            content = re.sub(r"\n+", "\n", content).strip()
            
            return {
                "title": title,
                "meta_description": meta_desc,
                "content": content
            }
        except Exception as e:
            print(f"❌ 提取内容失败: {e}")
            return {"title": "", "meta_description": "", "content": ""}

    def crawl(self, seed_urls, depth=0):
        if depth >= self.max_depth:
            return []
        
        results = []
        
        for url in seed_urls:
            if url in self.visited:
                continue
            
            domain = urlparse(url).netloc
            if domain not in self.domain_page_count:
                self.domain_page_count[domain] = 0
            if self.domain_page_count[domain] >= MAX_PAGES_PER_DOMAIN:
                continue
            
            print(f"🔍 爬取: {url} (深度: {depth})")
            
            self.visited.add(url)
            self.domain_page_count[domain] += 1
            
            html = self.fetch_page(url)
            if not html:
                continue
            
            content = self.extract_content(html)
            results.append({
                "url": url,
                "domain": domain,
                "depth": depth,
                **content,
                "crawled_at": datetime.now().isoformat()
            })
            
            links = self.extract_links(url, html)
            child_results = self.crawl(list(links), depth + 1)
            results.extend(child_results)
        
        return results

    def crawl_with_sitemap(self, base_url):
        sitemap_urls = [
            urljoin(base_url, "sitemap.xml"),
            urljoin(base_url, "sitemap.txt"),
            urljoin(base_url, "sitemap/index.xml")
        ]
        
        urls = []
        for sitemap_url in sitemap_urls:
            try:
                response = requests.get(sitemap_url, headers=HEADERS, timeout=10)
                if response.status_code == 200:
                    content = response.text
                    url_pattern = r"<loc>([^<]+)</loc>"
                    matches = re.findall(url_pattern, content)
                    urls.extend(matches)
            except Exception:
                continue
        
        return list(set(urls))


if __name__ == "__main__":
    crawler = Crawler(delay=1, max_depth=2)
    seed_urls = ["https://example.com"]
    results = crawler.crawl(seed_urls)
    
    print(f"\n✅ 爬取完成，共获取 {len(results)} 个页面")
    for result in results[:5]:
        print(f"\n📄 {result['title']}")
        print(f"🔗 {result['url']}")
        print(f"📝 内容长度: {len(result['content'])} 字符")