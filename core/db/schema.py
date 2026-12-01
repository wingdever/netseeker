"""建表、非破坏性列迁移，以及历史「实体名 -> entity_id」主表迁移。"""
import os
import shutil
from datetime import datetime

from .base import DB_PATH, get_conn, _eid


def init_db():
    conn = get_conn()
    c = conn.cursor()
    c.executescript(
        """
        CREATE TABLE IF NOT EXISTS jobs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            topic TEXT,
            status TEXT,
            overall_score REAL,
            num_sources INTEGER,
            created_at TEXT,
            finished_at TEXT,
            error TEXT
        );
        CREATE TABLE IF NOT EXISTS sources (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            job_id INTEGER,
            url TEXT,
            domain TEXT,
            title TEXT,
            status TEXT,
            kind TEXT DEFAULT 'thirdparty',
            sentence_count INTEGER,
            error TEXT
        );
        CREATE TABLE IF NOT EXISTS claims (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            job_id INTEGER,
            text TEXT,
            support_count INTEGER,
            credibility REAL,
            official_confirmed INTEGER DEFAULT 0,
            official_domains TEXT,
            domains TEXT
        );
        CREATE TABLE IF NOT EXISTS documents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            job_id INTEGER,
            topic TEXT,
            url TEXT,
            domain TEXT,
            title TEXT,
            kind TEXT DEFAULT 'thirdparty',
            content TEXT,
            summary TEXT,
            entity_id INTEGER,
            category_id INTEGER,
            created_at TEXT
        );
        CREATE TABLE IF NOT EXISTS credentials (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            domain TEXT UNIQUE,
            cookies TEXT,
            headers TEXT,
            note TEXT,
            updated_at TEXT
        );
        CREATE TABLE IF NOT EXISTS official_sites (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            entity TEXT UNIQUE NOT NULL,
            domains TEXT,
            note TEXT,
            org TEXT,
            intro TEXT,
            category_id INTEGER          -- 所属产品类目（对应 categories.id），可空
        );
        CREATE TABLE IF NOT EXISTS official_subdomains (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            entity_id INTEGER,            -- 对应 official_sites.id
            name TEXT,
            url TEXT,
            kind TEXT DEFAULT '产品',
            intro TEXT
        );
        CREATE TABLE IF NOT EXISTS official_pending (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ptype TEXT DEFAULT 'site',   -- 'site'（新实体/补域名） | 'sub'（子产品/项目）
            entity_id INTEGER,            -- 对应 official_sites.id
            domains TEXT,                 -- JSON，ptype='site' 用
            note TEXT,                    -- 分类，ptype='site' 用
            org TEXT,
            intro TEXT,
            name TEXT,                    -- ptype='sub' 用
            url TEXT,                     -- ptype='sub' 用
            kind TEXT DEFAULT '产品',     -- ptype='sub' 用
            source TEXT,                  -- 提案来源 / 依据（谁搜到的、出处）
            created_at TEXT
        );
        CREATE TABLE IF NOT EXISTS free_products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,                    -- 产品名（如：B站大会员）
            entity_id INTEGER,            -- 对应 official_sites.id（所属实体）
            free_note TEXT,               -- 免费说明 / 额度
            url TEXT,                     -- 参考链接（说明出处）
            category_id INTEGER,          -- 所属产品类目（对应 categories.id），可空
            created_at TEXT
        );
        CREATE TABLE IF NOT EXISTS paid_products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,                    -- 产品名（如：B站大会员）
            entity_id INTEGER,            -- 对应 official_sites.id（所属实体）
            url TEXT,                     -- 参考链接 / 价目出处
            prices TEXT,                  -- JSON 数组：[{label, price, note}]
            note TEXT,                    -- 备注
            category_id INTEGER,          -- 所属产品类目（对应 categories.id），可空
            created_at TEXT
        );
        CREATE TABLE IF NOT EXISTS entity_aliases (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            entity_id INTEGER,            -- 对应 official_sites.id
            alias TEXT,                   -- 别名 / 其它叫法
            UNIQUE(entity_id, alias)
        );
        CREATE TABLE IF NOT EXISTS categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,    -- 类目名（如：大语言模型API）
            description TEXT DEFAULT ''    -- 类目说明
        );
        CREATE TABLE IF NOT EXISTS category_relations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            parent_id INTEGER NOT NULL,   -- 更宽泛（上级）类目
            child_id INTEGER NOT NULL,    -- 更细分（下级）类目
            relation_type TEXT NOT NULL DEFAULT 'inherit',  -- 'inherit' 继承
            UNIQUE(parent_id, child_id, relation_type)
        );
        CREATE TABLE IF NOT EXISTS traits (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,    -- 性状名（如：上下文长度 / 是否支持函数调用）
            description TEXT DEFAULT ''    -- 性状说明
        );
        CREATE TABLE IF NOT EXISTS entity_traits (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            entity_id INTEGER NOT NULL,   -- 对应 official_sites.id
            trait_id INTEGER NOT NULL,    -- 对应 traits.id
            metric TEXT DEFAULT '',       -- 该实体在该性状上的参数指标（string）
            UNIQUE(entity_id, trait_id)
        );
        CREATE TABLE IF NOT EXISTS category_traits (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category_id INTEGER NOT NULL,   -- 对应 categories.id
            trait_id INTEGER NOT NULL,     -- 对应 traits.id
            UNIQUE(category_id, trait_id)
        );
        CREATE TABLE IF NOT EXISTS apikeys (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            provider_id INTEGER NOT NULL,   -- 对应 official_sites.id（LLM厂商实体）
            key TEXT NOT NULL,              -- API 密钥
            UNIQUE(provider_id, key)
        );
        CREATE TABLE IF NOT EXISTS symbols (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,             -- 符号名（允许重复）
            description TEXT DEFAULT ''     -- 说明
        );
        CREATE TABLE IF NOT EXISTS bilibili_videos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            bvid TEXT UNIQUE,               -- B站视频号（去重键）
            title TEXT,
            author TEXT,                    -- UP主名
            mid INTEGER,                    -- UP主 id
            play INTEGER DEFAULT 0,         -- 播放量
            duration INTEGER DEFAULT 0,     -- 时长（秒）
            pubdate INTEGER DEFAULT 0,      -- 发布时间（Unix 秒）
            url TEXT,
            keyword TEXT,                   -- 采集时用的搜索关键词
            created_at TEXT
        );
        """
    )
    conn.commit()
    conn.close()
    _ensure_columns()
    _migrate_to_entity_ids()


def _ensure_columns():
    """Non-destructive migration: add columns introduced after the DB was first
    created. CREATE TABLE IF NOT EXISTS won't alter existing tables, so a DB from
    an older schema would otherwise raise "no such column" on read/write.
    """
    conn = get_conn()
    c = conn.cursor()

    src_cols = {r[1] for r in c.execute("PRAGMA table_info(sources)").fetchall()}
    if "kind" not in src_cols:
        c.execute("ALTER TABLE sources ADD COLUMN kind TEXT DEFAULT 'thirdparty'")

    clm_cols = {r[1] for r in c.execute("PRAGMA table_info(claims)").fetchall()}
    if "official_confirmed" not in clm_cols:
        c.execute("ALTER TABLE claims ADD COLUMN official_confirmed INTEGER DEFAULT 0")
    if "official_domains" not in clm_cols:
        c.execute("ALTER TABLE claims ADD COLUMN official_domains TEXT")
    if "domains" not in clm_cols:
        c.execute("ALTER TABLE claims ADD COLUMN domains TEXT")
    if "relevance" not in clm_cols:
        c.execute("ALTER TABLE claims ADD COLUMN relevance REAL")
    if "relevant" not in clm_cols:
        c.execute("ALTER TABLE claims ADD COLUMN relevant INTEGER DEFAULT 1")

    job_cols = {r[1] for r in c.execute("PRAGMA table_info(jobs)").fetchall()}
    if "relevant_count" not in job_cols:
        c.execute("ALTER TABLE jobs ADD COLUMN relevant_count INTEGER")
    if "off_topic_count" not in job_cols:
        c.execute("ALTER TABLE jobs ADD COLUMN off_topic_count INTEGER")

    off_cols = {r[1] for r in c.execute("PRAGMA table_info(official_sites)").fetchall()}
    if "org" not in off_cols:
        c.execute("ALTER TABLE official_sites ADD COLUMN org TEXT")
    if "intro" not in off_cols:
        c.execute("ALTER TABLE official_sites ADD COLUMN intro TEXT")

    # 免费/付费表：provider 列改名为 entity（与官网登记表实体对应）
    fp_cols = {r[1] for r in c.execute("PRAGMA table_info(free_products)").fetchall()}
    if "provider" in fp_cols and "entity" not in fp_cols:
        c.execute("ALTER TABLE free_products RENAME COLUMN provider TO entity")
    pp_cols = {r[1] for r in c.execute("PRAGMA table_info(paid_products)").fetchall()}
    if "provider" in pp_cols and "entity" not in pp_cols:
        c.execute("ALTER TABLE paid_products RENAME COLUMN provider TO entity")

    # 类目外键：给实体主表与产品表加可空 category_id（幂等）
    off_cols = {r[1] for r in c.execute("PRAGMA table_info(official_sites)").fetchall()}
    if "category_id" not in off_cols:
        c.execute("ALTER TABLE official_sites ADD COLUMN category_id INTEGER")
    fp_cols2 = {r[1] for r in c.execute("PRAGMA table_info(free_products)").fetchall()}
    if "category_id" not in fp_cols2:
        c.execute("ALTER TABLE free_products ADD COLUMN category_id INTEGER")
    pp_cols2 = {r[1] for r in c.execute("PRAGMA table_info(paid_products)").fetchall()}
    if "category_id" not in pp_cols2:
        c.execute("ALTER TABLE paid_products ADD COLUMN category_id INTEGER")

    conn.commit()
    conn.close()


# ---------- 实体主表迁移：文本名 -> entity_id ----------
# 历史版本用实体名（TEXT）在各表间关联，改名会失联。这里幂等地把
# official_sites 升级为带 id 主键的实体主表，并把子表的 entity 文本列
# 换成 entity_id 外键。迁移前自动备份 netseeker.db。
def _backup_db():
    try:
        if os.path.exists(DB_PATH):
            ts = datetime.now().strftime("%Y%m%d-%H%M%S")
            shutil.copy2(DB_PATH, DB_PATH + f".bak-{ts}")
    except Exception:  # noqa: BLE001
        pass


def _migrate_to_entity_ids():
    """幂等：若 official_sites 已带 id 列则跳过。否则：
    1) 给 official_sites 加 id 主键；2) 把各子表的 entity/provider 文本列
    换成 entity_id INTEGER，并解析成对应 id（缺失的实体名自动补建）。
    """
    conn = get_conn()
    cols = {r[1] for r in conn.execute("PRAGMA table_info(official_sites)").fetchall()}
    if "id" in cols:
        conn.close()
        return
    _backup_db()
    # 1) official_sites -> 带 id 主键
    conn.execute("ALTER TABLE official_sites RENAME TO _os_old")
    conn.execute(
        "CREATE TABLE official_sites("
        "id INTEGER PRIMARY KEY AUTOINCREMENT, entity TEXT UNIQUE NOT NULL, "
        "domains TEXT, note TEXT, org TEXT, intro TEXT)"
    )
    conn.execute(
        "INSERT INTO official_sites(entity, domains, note, org, intro) "
        "SELECT entity, domains, note, org, intro FROM _os_old"
    )
    conn.execute("DROP TABLE _os_old")

    # 2) 子表：entity/provider 文本列 -> entity_id INTEGER
    children = {
        "official_subdomains": ["id", "entity_id", "name", "url", "kind", "intro"],
        "free_products":      ["id", "entity_id", "name", "free_note", "url", "created_at"],
        "paid_products":      ["id", "entity_id", "name", "url", "prices", "note", "created_at"],
        "official_pending":    ["id", "ptype", "entity_id", "domains", "note", "org",
                                 "intro", "name", "url", "kind", "source", "created_at"],
        "entity_aliases":     ["id", "entity_id", "alias"],
    }
    ty = {
        "id": "INTEGER PRIMARY KEY AUTOINCREMENT", "entity_id": "INTEGER",
        "domains": "TEXT", "prices": "TEXT", "created_at": "TEXT", "free_note": "TEXT",
        "url": "TEXT", "note": "TEXT", "org": "TEXT", "intro": "TEXT", "name": "TEXT",
        "kind": "TEXT DEFAULT '产品'", "ptype": "TEXT DEFAULT 'site'",
        "source": "TEXT", "alias": "TEXT",
    }
    for t, new_cols in children.items():
        tcols = {r[1] for r in conn.execute(f"PRAGMA table_info({t})").fetchall()}
        if "entity_id" in tcols:
            continue
        # 旧表的实体名来源列：'entity' 或 'provider'
        src = "entity" if "entity" in tcols else ("provider" if "provider" in tcols else None)
        if src:
            # 孤儿补建：子表引用了主表没有的实体名 -> 先建实体
            names = [r[0] for r in conn.execute(
                f"SELECT DISTINCT `{src}` FROM `{t}` WHERE `{src}` IS NOT NULL AND `{src}`<>''"
            ).fetchall()]
            for n in names:
                _eid(conn, n, autocreate=True)
        defs = ", ".join(
            (f"entity_id {ty['entity_id']}" if c == "entity_id" else f"{c} {ty.get(c, 'TEXT')}")
            for c in new_cols
        )
        extra = ", UNIQUE(entity_id, alias)" if t == "entity_aliases" else ""
        conn.execute(f"CREATE TABLE _{t}_new ({defs}{extra})")
        sel = []
        for c in new_cols:
            if c == "entity_id" and src:
                sel.append(f"(SELECT id FROM official_sites WHERE official_sites.entity = _old.`{src}`)")
            else:
                sel.append("_old.id" if c == "id" else c)
        cols_csv = ", ".join(new_cols)
        sel_csv = ", ".join(sel)
        conn.execute(f"INSERT OR IGNORE INTO _{t}_new ({cols_csv}) SELECT {sel_csv} FROM `{t}` _old")
        conn.execute(f"DROP TABLE `{t}`")
        conn.execute(f"ALTER TABLE _{t}_new RENAME TO `{t}`")
    conn.commit()
    conn.close()
