"""搜索索引模块：负责创建索引和执行搜索"""
import sqlite3
import re
from collections import defaultdict
from datetime import datetime

from core.db.base import get_conn


class SearchIndex:
    def __init__(self):
        self._ensure_tables()
    
    def _ensure_tables(self):
        conn = get_conn()
        c = conn.cursor()
        
        c.execute('''
            CREATE TABLE IF NOT EXISTS web_pages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                url TEXT NOT NULL UNIQUE,
                title TEXT,
                content TEXT,
                meta_description TEXT,
                domain TEXT,
                crawled_at TEXT,
                status TEXT DEFAULT 'pending',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        c.execute('''
            CREATE TABLE IF NOT EXISTS search_index (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                keyword TEXT NOT NULL,
                page_id INTEGER NOT NULL,
                relevance_score REAL DEFAULT 0.0,
                FOREIGN KEY (page_id) REFERENCES web_pages(id) ON DELETE CASCADE,
                UNIQUE(keyword, page_id)
            )
        ''')
        
        c.execute('CREATE INDEX IF NOT EXISTS idx_web_pages_url ON web_pages(url)')
        c.execute('CREATE INDEX IF NOT EXISTS idx_web_pages_domain ON web_pages(domain)')
        c.execute('CREATE INDEX IF NOT EXISTS idx_search_index_keyword ON search_index(keyword)')
        c.execute('CREATE INDEX IF NOT EXISTS idx_search_index_page_id ON search_index(page_id)')
        
        conn.commit()
        conn.close()
    
    def _tokenize(self, text):
        text = re.sub(r'[^\w\s]', ' ', text.lower())
        tokens = text.split()
        stop_words = {'the', 'and', 'or', 'but', 'is', 'are', 'was', 'were', 
                      'be', 'been', 'being', 'have', 'has', 'had', 'do', 'does', 
                      'did', 'will', 'would', 'could', 'should', 'may', 'might',
                      'a', 'an', 'this', 'that', 'these', 'those', 'it', 'its',
                      'of', 'in', 'for', 'on', 'with', 'at', 'by', 'from', 'to'}
        return [t for t in tokens if len(t) > 2 and t not in stop_words]
    
    def _calculate_relevance(self, keyword, content, title, meta_desc):
        score = 0.0
        keyword_lower = keyword.lower()
        
        if title and keyword_lower in title.lower():
            score += 3.0 * (title.lower().count(keyword_lower))
        
        if meta_desc and keyword_lower in meta_desc.lower():
            score += 2.0 * (meta_desc.lower().count(keyword_lower))
        
        if content and keyword_lower in content.lower():
            score += 1.0 * (content.lower().count(keyword_lower))
        
        return score
    
    def add_page(self, url, title, content, meta_description, domain, crawled_at=None):
        conn = get_conn()
        c = conn.cursor()
        
        try:
            c.execute('''
                INSERT OR REPLACE INTO web_pages 
                (url, title, content, meta_description, domain, crawled_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (url, title, content, meta_description, domain, 
                  crawled_at or datetime.now().isoformat(), datetime.now().isoformat()))
            
            page_id = c.lastrowid
            
            all_text = f"{title or ''} {meta_description or ''} {content or ''}"
            keywords = self._tokenize(all_text)
            
            keyword_counts = defaultdict(int)
            for kw in keywords:
                keyword_counts[kw] += 1
            
            for keyword, count in keyword_counts.items():
                relevance = self._calculate_relevance(keyword, content, title, meta_description)
                c.execute('''
                    INSERT OR REPLACE INTO search_index (keyword, page_id, relevance_score)
                    VALUES (?, ?, ?)
                ''', (keyword, page_id, relevance))
            
            conn.commit()
            return page_id
        except Exception as e:
            print(f"❌ 添加页面失败: {e}")
            conn.rollback()
            return None
        finally:
            conn.close()
    
    def search(self, query, limit=10):
        conn = get_conn()
        c = conn.cursor()
        
        try:
            keywords = self._tokenize(query)
            if not keywords:
                return []
            
            placeholders = ",".join("?" * len(keywords))
            c.execute(f'''
                SELECT wp.id, wp.url, wp.title, wp.meta_description, 
                       SUM(si.relevance_score) as total_score
                FROM web_pages wp
                JOIN search_index si ON wp.id = si.page_id
                WHERE si.keyword IN ({placeholders})
                GROUP BY wp.id
                ORDER BY total_score DESC
                LIMIT ?
            ''', keywords + [limit])
            
            results = []
            for row in c.fetchall():
                results.append({
                    "id": row[0],
                    "url": row[1],
                    "title": row[2],
                    "meta_description": row[3],
                    "relevance_score": row[4]
                })
            
            return results
        except Exception as e:
            print(f"❌ 搜索失败: {e}")
            return []
        finally:
            conn.close()
    
    def get_page(self, page_id):
        conn = get_conn()
        c = conn.cursor()
        
        try:
            c.execute('SELECT * FROM web_pages WHERE id = ?', (page_id,))
            row = c.fetchone()
            if row:
                return {
                    "id": row[0], "url": row[1], "title": row[2], "content": row[3],
                    "meta_description": row[4], "domain": row[5], "crawled_at": row[6],
                    "status": row[7], "created_at": row[8], "updated_at": row[9]
                }
            return None
        finally:
            conn.close()
    
    def get_page_by_url(self, url):
        conn = get_conn()
        c = conn.cursor()
        
        try:
            c.execute('SELECT * FROM web_pages WHERE url = ?', (url,))
            row = c.fetchone()
            if row:
                return {
                    "id": row[0], "url": row[1], "title": row[2], "content": row[3],
                    "meta_description": row[4], "domain": row[5], "crawled_at": row[6],
                    "status": row[7], "created_at": row[8], "updated_at": row[9]
                }
            return None
        finally:
            conn.close()
    
    def delete_page(self, page_id):
        conn = get_conn()
        c = conn.cursor()
        
        try:
            c.execute('DELETE FROM web_pages WHERE id = ?', (page_id,))
            conn.commit()
            return c.rowcount > 0
        except Exception as e:
            print(f"❌ 删除页面失败: {e}")
            conn.rollback()
            return False
        finally:
            conn.close()
    
    def get_stats(self):
        conn = get_conn()
        c = conn.cursor()
        
        try:
            c.execute('SELECT COUNT(*) FROM web_pages')
            page_count = c.fetchone()[0]
            
            c.execute('SELECT COUNT(DISTINCT keyword) FROM search_index')
            keyword_count = c.fetchone()[0]
            
            c.execute('SELECT COUNT(*) FROM search_index')
            index_count = c.fetchone()[0]
            
            return {
                "total_pages": page_count,
                "total_keywords": keyword_count,
                "total_index_entries": index_count
            }
        finally:
            conn.close()


if __name__ == "__main__":
    index = SearchIndex()
    
    page_id = index.add_page(
        url="https://example.com/test",
        title="Test Page",
        content="This is a test page about search engines and web crawling.",
        meta_description="A test page for search functionality",
        domain="example.com"
    )
    print(f"添加页面ID: {page_id}")
    
    results = index.search("search engines")
    print(f"\n搜索结果:")
    for result in results:
        print(f"📄 {result['title']} - {result['url']} (相关性: {result['relevance_score']:.2f})")
    
    stats = index.get_stats()
    print(f"\n统计信息: {stats}")