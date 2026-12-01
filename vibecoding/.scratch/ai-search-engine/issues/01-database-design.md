# 01 — 数据库表结构设计

**What to build:** 设计并创建SQLite3数据库表，支持网页存储和搜索索引功能

**Blocked by:** None — can start immediately

**Status:** ready-for-agent

- [ ] 创建 web_pages 表（id, url, title, content, meta_description, crawled_at, status）
- [ ] 创建 search_index 表（id, keyword, page_id, relevance_score）
- [ ] 添加必要的索引以优化查询性能