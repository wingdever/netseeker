# 数据库操作指南

NetSeeker 使用 SQLite 作为本地数据库，所有数据存储在单个文件中。本指南介绍如何查看和操作数据库。

---

## 一、数据库基本信息

### 数据库位置
```
netseeker/netseeker.db
```

### 数据库备份
系统会自动创建备份文件：
```
netseeker/netseeker.db.bak-YYYYMMDD-HHMMSS
```

### 主要数据表

| 表名 | 用途 | 关键字段 |
|------|------|----------|
| `official_sites` | 实体/官网登记表 | id, entity, domains, org, intro |
| `free_products` | 免费额度表 | id, name, entity_id, free_note, url |
| `paid_products` | 付费价目表 | id, name, entity_id, prices, url |
| `categories` | 类目表 | id, name, description |
| `traits` | 性状表 | id, name, description |
| `entity_traits` | 实体性状关联 | id, entity_id, trait_id, metric |
| `entity_aliases` | 实体别名 | id, entity_id, alias |
| `apikeys` | API 密钥存储 | id, provider_id, api_key |

---

## 二、使用项目内置 SQL 控制台

### 访问方式
1. 启动项目：`make run`
2. 打开浏览器访问：`http://localhost:8014`
3. 点击左侧导航「🗄️ 数据台」
4. 选择「💻 SQL」标签页

### 功能特点
- ✅ **SELECT / PRAGMA** 语句直接执行
- ⚠️ **INSERT / UPDATE / DELETE / DDL** 需要二次确认
- 📋 支持快速查看常用表
- 📜 历史记录自动保存（点击可回填）

### 使用示例

```sql
-- 查看所有实体
SELECT * FROM official_sites LIMIT 20;

-- 查看免费产品及所属实体
SELECT fp.name, os.entity, fp.free_note 
FROM free_products fp 
JOIN official_sites os ON fp.entity_id = os.id;

-- 查看某个实体的性状参数
SELECT t.name, et.metric 
FROM entity_traits et 
JOIN traits t ON et.trait_id = t.id 
WHERE et.entity_id = 21;

-- 查看表结构
PRAGMA table_info('free_products');
```

---

## 三、使用命令行工具

### 安装 sqlite3
```bash
# Debian/Ubuntu
sudo apt-get install sqlite3

# macOS (已预装)
# Windows: 下载 SQLite Tools
```

### 基本操作

```bash
# 进入数据库
sqlite3 netseeker.db

# 查看所有表
sqlite> .tables

# 查看表结构
sqlite> .schema official_sites

# 执行查询
sqlite> SELECT * FROM official_sites LIMIT 10;

# 格式化输出
sqlite> .mode column
sqlite> .headers on
sqlite> SELECT id, entity, domains FROM official_sites;

# 导出数据到 CSV
sqlite> .output entities.csv
sqlite> SELECT * FROM official_sites;
sqlite> .output stdout

# 退出
sqlite> .exit
```

### 常用 SQL 查询

```sql
-- 1. 统计各类数据数量
SELECT '实体' as type, COUNT(*) as count FROM official_sites
UNION ALL
SELECT '免费产品', COUNT(*) FROM free_products
UNION ALL
SELECT '付费产品', COUNT(*) FROM paid_products
UNION ALL
SELECT '类目', COUNT(*) FROM categories
UNION ALL
SELECT '性状', COUNT(*) FROM traits;

-- 2. 查看实体及其所有产品
SELECT 
    os.entity,
    (SELECT COUNT(*) FROM free_products fp WHERE fp.entity_id = os.id) as free_count,
    (SELECT COUNT(*) FROM paid_products pp WHERE pp.entity_id = os.id) as paid_count
FROM official_sites os
ORDER BY os.entity;

-- 3. 查找没有关联性状的实体
SELECT os.entity 
FROM official_sites os 
LEFT JOIN entity_traits et ON os.id = et.entity_id 
WHERE et.entity_id IS NULL;

-- 4. 查看某类目下的所有产品
SELECT fp.name, os.entity 
FROM free_products fp 
JOIN official_sites os ON fp.entity_id = os.id 
WHERE fp.category_id = (SELECT id FROM categories WHERE name = '大语言模型 API');

-- 5. 更新实体别名
UPDATE entity_aliases 
SET alias = '新别名' 
WHERE id = 123;

-- 6. 删除无效数据
DELETE FROM free_products 
WHERE entity_id NOT IN (SELECT id FROM official_sites);
```

---

## 四、数据导入导出

### 导出整个数据库
```bash
# 导出为 SQL 文件
sqlite3 netseeker.db .dump > backup.sql

# 导出为 JSON（需要 Python）
python3 -c "
import sqlite3
import json

conn = sqlite3.connect('netseeker.db')
conn.row_factory = sqlite3.Row

# 导出所有表
data = {}
cursor = conn.execute(\"SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'\")
for row in cursor.fetchall():
    table_name = row['name']
    cursor2 = conn.execute(f\"SELECT * FROM {table_name}\")
    data[table_name] = [dict(r) for r in cursor2.fetchall()]

with open('netseeker_data.json', 'w', encoding='utf-8') as f:
    json.dump(data, f, ensure_ascii=False, indent=2)

conn.close()
print('导出完成')
"
```

### 导入数据
```bash
# 从 SQL 文件导入
sqlite3 netseeker.db < backup.sql
```

---

## 五、数据清理与维护

### 清理孤立数据
```sql
-- 删除没有对应实体的产品
DELETE FROM free_products WHERE entity_id NOT IN (SELECT id FROM official_sites);
DELETE FROM paid_products WHERE entity_id NOT IN (SELECT id FROM official_sites);
DELETE FROM entity_traits WHERE entity_id NOT IN (SELECT id FROM official_sites);
DELETE FROM entity_traits WHERE trait_id NOT IN (SELECT id FROM traits);

-- 清理空别名
DELETE FROM entity_aliases WHERE alias IS NULL OR alias = '';

-- 清理重复条目
DELETE FROM entity_aliases 
WHERE id NOT IN (
    SELECT MIN(id) 
    FROM entity_aliases 
    GROUP BY entity_id, alias
);
```

### 优化数据库
```sql
-- 清理已删除数据，优化空间
VACUUM;

-- 重建索引
REINDEX;
```

---

## 六、注意事项

1. **备份优先**：执行写入操作前建议备份数据库
2. **事务安全**：复杂操作建议使用事务
3. **性能考虑**：大数据量查询建议使用 LIMIT
4. **编码问题**：确保使用 UTF-8 编码
5. **文件权限**：确保 `netseeker.db` 文件可读写

---

## 七、故障排除

### 数据库文件损坏
```bash
# 尝试修复
sqlite3 netseeker.db "PRAGMA integrity_check;"

# 如果损坏，从备份恢复
cp netseeker.db.bak-YYYYMMDD-HHMMSS netseeker.db
```

### 锁问题
```bash
# 查找占用进程
lsof netseeker.db

# 杀死占用进程
kill -9 <PID>
```