"""SQLite 存储层（拆分为业务域子模块）。

调用方按子模块显式访问，例如：
    from core import db
    db.entities.create_entity("腾讯")
    db.jobs.create_job(topic, n)
    db.official.list_official_sites()

子模块一览：
- base        连接 / 时间戳 / 实体辅助（get_conn 等）
- schema      建表与迁移（init_db）
- entities    实体主表
- credentials 凭证
- official    官网登记表 + 子产品 + 待确认队列
- products    免费额度 + 付费价目
- aliases     实体别名
- categories  类目 + 继承关系 + 绑定
- traits      性状 + 实体/类目性状关联
- seed        种子数据
- jobs        任务 / 来源 / 说法
"""
from . import base
from . import schema
from . import entities
from . import credentials
from . import categories
from . import official
from . import products
from . import aliases
from . import traits
from . import relations
from . import relation_categories
from . import symbols
from . import seed
from . import jobs
from . import documents
from . import bilibili

__all__ = [
    "base", "schema", "entities", "credentials", "categories", "official",
    "products", "aliases", "traits", "relations", "relation_categories", "symbols",
    "seed", "jobs", "documents", "bilibili",
]
