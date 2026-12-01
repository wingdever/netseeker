# NetSeeker 搜索API文档

## 概述

本文档描述了NetSeeker搜索功能的API接口，包括网页爬取、本地搜索和网页管理等功能。

## API端点

### 1. 爬取网页

**POST** `/api/crawl`

爬取指定URL的网页内容并建立搜索索引。

**请求体：**
```json
{
    "url": "https://example.com",
    "max_depth": 2,
    "delay": 1
}
```

| 参数 | 类型 | 必填 | 说明 |
|-----|------|-----|------|
| url | string | 是 | 要爬取的起始URL |
| max_depth | int | 否 | 最大爬取深度，默认2 |
| delay | int | 否 | 请求间隔（秒），默认1 |

**响应：**
```json
{
    "ok": true,
    "total_crawled": 10,
    "total_indexed": 10,
    "urls": ["https://example.com", ...]
}
```

### 2. 本地搜索

**GET** `/api/search/local?query=xxx&limit=10`

搜索本地索引中的网页。

**参数：**

| 参数 | 类型 | 必填 | 说明 |
|-----|------|-----|------|
| query | string | 是 | 搜索关键词 |
| limit | int | 否 | 返回结果数量，默认10 |

**响应：**
```json
{
    "results": [
        {
            "id": 1,
            "url": "https://example.com",
            "title": "Example Domain",
            "meta_description": "This is an example",
            "relevance_score": 5.0
        }
    ]
}
```

### 3. 获取网页内容

**GET** `/api/pages/{page_id}`

根据ID获取网页的详细内容。

**路径参数：**

| 参数 | 类型 | 说明 |
|-----|------|------|
| page_id | int | 网页ID |

**响应：**
```json
{
    "id": 1,
    "url": "https://example.com",
    "title": "Example Domain",
    "content": "This is the content...",
    "meta_description": "Description",
    "domain": "example.com",
    "crawled_at": "2026-07-24T12:00:00",
    "status": "pending",
    "created_at": "2026-07-24T12:00:00",
    "updated_at": "2026-07-24T12:00:00"
}
```

### 4. 获取搜索统计

**GET** `/api/search/stats`

获取搜索索引的统计信息。

**响应：**
```json
{
    "total_pages": 100,
    "total_keywords": 500,
    "total_index_entries": 2000
}
```

### 5. 删除网页

**DELETE** `/api/pages/{page_id}`

删除指定网页及其索引。

**路径参数：**

| 参数 | 类型 | 说明 |
|-----|------|------|
| page_id | int | 网页ID |

**响应：**
```json
{
    "ok": true
}
```

## 使用示例

### 爬取网页
```bash
curl -X POST http://localhost:8000/api/crawl \
  -H "Content-Type: application/json" \
  -d '{"url": "https://example.com", "max_depth": 1}'
```

### 搜索网页
```bash
curl "http://localhost:8000/api/search/local?query=人工智能&limit=5"
```

### 获取网页内容
```bash
curl http://localhost:8000/api/pages/1
```

### 获取统计信息
```bash
curl http://localhost:8000/api/search/stats
```

### 删除网页
```bash
curl -X DELETE http://localhost:8000/api/pages/1
```

## 浏览器子页面

访问爬取的网页内容可以通过浏览器子页面：

```
http://localhost:8000/browser?page_id=1
```

## 注意事项

1. 爬取时请遵守目标网站的robots.txt协议
2. 建议设置合理的delay避免对目标网站造成压力
3. 本地搜索基于关键词匹配，不支持语义搜索（语义搜索功能开发中）
4. 搜索结果按相关性排序，相关性计算基于标题、元描述和正文内容