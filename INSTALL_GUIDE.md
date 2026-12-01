# NetSeeker 搜索功能安装指南

## 概述

本指南描述了如何集成新创建的搜索功能模块到NetSeeker项目中。

## 已创建的文件

| 文件路径 | 说明 |
|---------|------|
| `core/crawler.py` | 网页爬虫模块 |
| `core/search_index.py` | 搜索索引模块 |
| `templates/views/browser.html` | 浏览器子页面 |
| `static/js/browser.js` | 浏览器页面JS |
| `static/css/browser.css` | 浏览器页面样式 |
| `api/search_routes.py` | API路由模块 |
| `docs/search_api.md` | API文档 |

## 手动集成步骤

### 步骤1：更新 app.py 添加新路由

**需要修改的文件：** `app.py`

**修改内容：**

1. 在文件顶部添加导入：
```python
from api.search_routes import router as search_router
```

2. 在 `db.schema.init_db()` 之后添加：
```python
app.include_router(search_router)
```

3. 添加浏览器页面路由：
```python
@app.get("/browser")
def browser(request: Request):
    return templates.TemplateResponse("views/browser.html", {"request": request})
```

### 步骤2：更新主样式文件（可选）

**文件：** `static/css/styles.css`

在文件末尾添加：
```css
/* 引入浏览器页面样式 */
@import url('browser.css');
```

### 步骤3：更新模板索引页面（可选）

**文件：** `templates/index.html`

添加一个链接到浏览器页面的导航按钮：
```html
<a href="/browser" class="nav-link">网页浏览器</a>
```

## 测试验证

### 1. 启动服务
```bash
cd netseeker
uvicorn app:app --host 0.0.0.0 --port 8000
```

### 2. 测试爬取API
```bash
curl -X POST http://localhost:8000/api/crawl \
  -H "Content-Type: application/json" \
  -d '{"url": "https://example.com", "max_depth": 1}'
```

### 3. 测试本地搜索
```bash
curl "http://localhost:8000/api/search/local?query=example&limit=5"
```

### 4. 测试浏览器页面
在浏览器中访问：
```
http://localhost:8000/browser?page_id=1
```

### 5. 查看统计信息
```bash
curl http://localhost:8000/api/search/stats
```

## 功能说明

### 爬虫模块
- 支持种子URL初始化
- 支持链接跟随爬取
- 支持站点地图解析
- 自动提取页面标题、元描述和正文内容
- 可配置爬取深度和请求间隔

### 搜索索引模块
- 自动创建搜索索引表
- 支持关键词分词和相关性计算
- 按相关性排序搜索结果
- 支持网页的增删查操作

### 浏览器子页面
- 展示爬取的网页内容
- 支持返回搜索结果页面
- 响应式设计，支持移动端

## 配置说明

### 爬虫配置（core/crawler.py）
- `CRAWL_DELAY`: 请求间隔，默认1秒
- `MAX_DEPTH`: 最大爬取深度，默认3
- `MAX_PAGES_PER_DOMAIN`: 每域名最大爬取页面数，默认20

### 搜索配置（core/search_index.py）
- 自动创建数据库表和索引
- 支持SQLite3数据库

## 注意事项

1. 爬取时请遵守目标网站的robots.txt协议
2. 建议设置合理的CRAWL_DELAY避免对目标网站造成压力
3. 首次运行时会自动创建必要的数据库表
4. 搜索索引会占用一定的数据库空间，请定期清理不需要的网页

## 下一步

完成集成后，可以继续实现：
- AI智能搜索建议功能
- 语义理解搜索功能
- 搜索结果页面优化
- 用户界面改进