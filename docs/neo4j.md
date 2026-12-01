# Neo4j 知识图谱集成文档

## 服务管理

```bash
# 启动 Neo4j 服务
sudo systemctl start neo4j

# 查看服务状态
sudo systemctl status neo4j

# 停止服务
sudo systemctl stop neo4j

# 重启服务
sudo systemctl restart neo4j

# 设置开机自启
sudo systemctl enable neo4j
```

## 日志查看

```bash
sudo cat /var/log/neo4j/neo4j.log
```

## 权限设置

```bash
sudo chown -R neo4j:neo4j /var/lib/neo4j
sudo chown -R neo4j:neo4j /var/log/neo4j
```

## 连接信息

- **协议**: Bolt
- **端口**: 7687
- **用户**: neo4j
- **密码**: 3.1415926
http://localhost:7687


## API 端点

### 实体管理

- `POST /api/kg/entity` - 创建实体
- `GET /api/kg/entity?name=xxx&label=xxx` - 查询实体

### 关系管理

- `POST /api/kg/relation` - 创建关系

### 知识图谱构建

- `POST /api/kg/build` - 从文本构建知识图谱
- `POST /api/kg/pipeline/crawl` - 爬取网页并导入
- `POST /api/kg/pipeline/search` - 搜索主题并导入
- `POST /api/kg/pipeline/batch` - 批量导入URL

### 图谱查询

- `GET /api/kg/entity/{name}/related` - 获取相关实体
- `GET /api/kg/path` - 查找实体间路径
- `GET /api/kg/stats` - 获取图谱统计

## 实体类型

| 类型 | 说明 |
|------|------|
| Organization | 组织/公司 |
| Person | 人物 |
| Product | 产品 |
| Technology | 技术 |
| Concept | 概念 |
| Domain | 领域/行业 |

## 关系类型

| 类型 | 说明 |
|------|------|
| HAS_PRODUCT | 拥有产品 |
| DEVELOPED_BY | 由...开发 |
| USES_TECHNOLOGY | 使用技术 |
| BELONGS_TO | 属于 |
| RELATED_TO | 相关 |
| FOUNDED_BY | 由...创立 |
| PART_OF | 属于...的一部分 |