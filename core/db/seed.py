"""种子数据：预置常见实体官方域名 / 子产品 / 别名合并（幂等）。

常见实体的官方域名预置，让空的「官网登记表」开箱即有内容。
entity 用「中文名」（匹配逻辑是 entity in topic.lower()，中文名命中率最高）。
仅插入当前缺失的实体，重复调用安全；已存在的不覆盖（不破坏用户手动登记）。
"""
import json

from .base import get_conn, _eid
from .categories import create_category, add_category_relation
from .official import list_official_sites, list_official_subdomains

_SEED_OFFICIAL_SITES = [
    # 互联网 / 科技
    ("腾讯", ["tencent.com", "qq.com"], "互联网 / 科技", "民营（腾讯控股，港交所上市）", "社交、游戏、云与产业互联网的科技巨头"),
    ("阿里巴巴", ["alibabagroup.com", "alibaba.com"], "互联网 / 科技", "民营（阿里巴巴集团，纽交所/港交所上市）", "电商、云计算与数字娱乐集团"),
    ("字节跳动", ["bytedance.com", "volcengine.com"], "互联网 / 科技", "民营（未上市）", "抖音/TikTok/飞书母公司，推荐引擎见长"),
    ("百度", ["baidu.com"], "互联网 / 科技", "民营（纳斯达克上市）", "中文搜索引擎与 Apollo 自动驾驶"),
    ("小米", ["mi.com", "xiaomi.com"], "互联网 / 科技", "民营（港交所上市）", "智能手机与 AIoT 硬件厂商"),
    ("京东", ["jd.com"], "互联网 / 科技", "民营（纳斯达克/港交所上市）", "自营电商与京东物流"),
    ("美团", ["meituan.com"], "互联网 / 科技", "民营（港交所上市）", "本地生活服务（外卖/到店/打车）平台"),
    ("网易", ["163.com", "netease.com"], "互联网 / 科技", "民营（纳斯达克上市）", "游戏、邮箱与音乐（云音乐）公司"),
    ("新浪", ["sina.com.cn"], "互联网 / 科技", "民营（已完成私有化）", "门户网站与微博（Weibo）运营方"),
    ("搜狐", ["sohu.com"], "互联网 / 科技", "民营（纳斯达克上市）", "门户、输入法与畅游游戏公司"),
    ("华为", ["huawei.com"], "互联网 / 科技", "民营（员工持股的民营企业）", "通信设备与消费电子/鸿蒙生态"),
    ("哔哩哔哩", ["bilibili.com"], "互联网 / 科技", "民营（纳斯达克/港交所上市）", "年轻人文化社区与视频平台"),
    ("滴滴", ["didiglobal.com"], "互联网 / 科技", "民营（曾纽交所上市，已退市）", "网约车与出行服务平台"),
    ("快手", ["kuaishou.com"], "互联网 / 科技", "民营（港交所上市）", "短视频与直播电商平台"),
    ("蚂蚁集团", ["antgroup.com"], "互联网 / 科技", "民营（阿里系，混改后多股东）", "金融科技与支付宝运营方"),
    # AI / 大模型
    ("OpenAI", ["openai.com"], "AI / 大模型", "美国民营（非营利转营利子公司，微软持股）", "GPT 系列大模型与 ChatGPT 开发商"),
    ("Anthropic", ["anthropic.com"], "AI / 大模型", "美国民营（Amazon/Google 等投资）", "Claude 大模型开发商，强调 AI 安全"),
    ("Google", ["google.com", "blog.google"], "AI / 大模型", "美国上市（Alphabet 子公司）", "搜索引擎与 Gemini 大模型母公司"),
    ("DeepSeek", ["deepseek.com"], "AI / 大模型", "中国民营（幻方量化旗下）", "开源大模型 DeepSeek 系列开发商"),
    ("月之暗面", ["moonshot.cn"], "AI / 大模型", "中国民营（未上市）", "Kimi 智能助手开发商"),
    ("智谱", ["zhipuai.cn"], "AI / 大模型", "中国民营（清华系孵化）", "GLM 大模型与 ChatGLM 开发商"),
    ("百川", ["baichuan-ai.com"], "AI / 大模型", "中国民营（王小川创立）", "Baichuan 系列大模型开发商"),
    ("星火", ["xfyun.cn"], "AI / 大模型", "中国民营（科大讯飞）", "科大讯飞推出的认知大模型"),
    ("文心", ["baidu.com"], "AI / 大模型", "中国民营（百度）", "百度 ERNIE 大模型品牌"),
    ("通义", ["alibabacloud.com"], "AI / 大模型", "中国民营（阿里云）", "阿里云通义千问大模型品牌"),
    # 财经 / 机构
    ("国家统计局", ["stats.gov.cn"], "财经 / 机构", "国务院直属机构（政府）", "全国国民经济与社会发展统计主管部门"),
    ("中国人民银行", ["pbc.gov.cn"], "财经 / 机构", "国务院组成部门（中央银行）", "中国的中央银行，货币政策主管部门"),
    ("中国证监会", ["csrc.gov.cn"], "财经 / 机构", "国务院直属事业单位（监管机构）", "证券期货市场监督管理机构"),
    ("国家外汇管理局", ["safe.gov.cn"], "财经 / 机构", "央行管理的国家局（政府）", "外汇储备与外汇收支管理"),
    ("上海证券交易所", ["sse.com.cn"], "财经 / 机构", "全国性证券交易场所（自律组织）", "沪市股票/债券/基金交易场所"),
    ("深圳证券交易所", ["szse.cn"], "财经 / 机构", "全国性证券交易场所（自律组织）", "深市股票/债券/基金交易场所"),
    ("世界银行", ["worldbank.org"], "财经 / 机构", "国际金融机构（联合国专门机构成员）", "为全球发展提供贷款与减贫支持"),
    ("国际货币基金组织", ["imf.org"], "财经 / 机构", "国际金融机构（联合国专门机构）", "维护国际货币与金融稳定"),
    # 高校
    ("清华大学", ["tsinghua.edu.cn"], "高校", "中央直管高校（公立）", "综合性研究型大学，工科见长"),
    ("北京大学", ["pku.edu.cn"], "高校", "中央直管高校（公立）", "综合性研究型大学，文理见长"),
    ("复旦大学", ["fudan.edu.cn"], "高校", "中央直管高校（公立）", "上海综合性研究型大学"),
    ("浙江大学", ["zju.edu.cn"], "高校", "中央直管高校（公立）", "杭州综合性研究型大学"),
    ("上海交通大学", ["sjtu.edu.cn"], "高校", "中央直管高校（公立）", "以工医商见长的综合性大学"),
    # 生活 / 消费
    ("12306", ["12306.cn"], "生活 / 消费", "中国国家铁路集团（国有）", "铁路客票官方购票平台"),
    ("中国铁路", ["12306.cn"], "生活 / 消费", "中国国家铁路集团（国有）", "铁路运输与客运服务运营方"),
    ("顺丰", ["sf-express.com"], "生活 / 消费", "民营（深交所上市）", "快递物流与供应链服务商"),
    ("招商银行", ["cmbchina.com"], "生活 / 消费", "国有控股股份制（港沪上市）", "零售银行与财富管理见长"),
    ("中国工商银行", ["icbc.com.cn"], "生活 / 消费", "国有大型商业银行（沪港伦上市）", "资产规模居前的国有商业银行"),
    # 工具 / 开发者
    ("GitHub", ["github.com"], "工具 / 开发者", "美国民营（Microsoft 子公司）", "全球代码托管与协作开发平台"),
    ("GitLab", ["gitlab.com"], "工具 / 开发者", "美国民营（纳斯达克上市）", "DevOps 与代码托管一体化平台"),
    ("Apple", ["apple.com"], "工具 / 开发者", "美国上市（NASDAQ: AAPL）", "iPhone/Mac 与软硬件生态公司"),
    ("微软", ["microsoft.com"], "工具 / 开发者", "美国上市（NASDAQ: MSFT）", "Windows/Office/云（Azure）与 OpenAI 投资方"),
    ("Cloudflare", ["cloudflare.com"], "工具 / 开发者", "美国上市（NYSE: NET）", "CDN、DNS 与边缘安全网络服务商"),
]

# 子产品 / 项目 / 子品牌（entity 须与上方 official_sites 的实体对应）
# 元组：(entity, name, url, kind, intro)
_SEED_OFFICIAL_SUBDOMAINS = [
    # 腾讯
    ("腾讯", "微信", "weixin.qq.com", "产品", "月活超 10 亿的即时通讯与移动支付应用"),
    ("腾讯", "QQ", "im.qq.com", "产品", "老牌即时通讯与社交平台"),
    ("腾讯", "腾讯云", "cloud.tencent.com", "产品", "公有云与 ToB 技术中台"),
    ("腾讯", "腾讯会议", "meeting.tencent.com", "产品", "音视频会议产品"),
    ("腾讯", "企业微信", "work.weixin.qq.com", "产品", "企业级 IM 与办公协同"),
    ("腾讯", "腾讯文档", "docs.qq.com", "产品", "在线协作文档"),
    ("腾讯", "腾讯游戏", "game.qq.com", "产品", "游戏发行与运营（含王者荣耀等）"),
    ("腾讯", "微信支付", "pay.weixin.qq.com", "产品", "移动支付与商户能力"),
    ("腾讯", "腾讯视频", "v.qq.com", "产品", "长视频平台"),
    ("腾讯", "腾讯地图", "map.qq.com", "产品", "地图与位置服务"),
    ("腾讯", "腾讯混元", "hunyuan.tencent.com", "产品", "腾讯自研大模型"),
    ("腾讯", "WorkBuddy", "codebuddy.ai", "产品", "腾讯 AI 编程助手（含对话 / 智能体 / 技能）"),
]

# 已知「同一实体、多种叫法」的合并规则：(别名实体, 规范实体)
# 用于把历史上分别建行的重复实体合并成一行，并把别名登记进 entity_aliases，
# 使得搜索别名也能命中规范实体。幂等，重复执行安全。
_MERGE_PAIRS = [
    ("B站", "哔哩哔哩"),
    ("阿里", "阿里巴巴"),
    ("蚂蚁", "蚂蚁集团"),
    ("Kimi", "月之暗面"),
    ("Microsoft", "微软"),
]
# 预置别名映射（规范实体, 别名），与上面的对偶一致。
_SEED_ALIASES = [
    ("哔哩哔哩", "B站"),
    ("阿里巴巴", "阿里"),
    ("蚂蚁集团", "蚂蚁"),
    ("月之暗面", "Kimi"),
    ("微软", "Microsoft"),
]


def consolidate_known_aliases(conn):
    """幂等地把官方登记表里已知的重复实体（如 B站 / 哔哩哔哩）合并为规范实体，
    并将别名登记到 entity_aliases。已合并过的不会重复处理。"""
    remap_sqls = [
        "UPDATE official_subdomains SET entity_id=? WHERE entity_id=?",
        "UPDATE free_products SET entity_id=? WHERE entity_id=?",
        "UPDATE paid_products SET entity_id=? WHERE entity_id=?",
        "UPDATE official_pending SET entity_id=? WHERE entity_id=?",
    ]
    for alias_e, canonical in _MERGE_PAIRS:
        alias_id = _eid(conn, alias_e)
        canon_id = _eid(conn, canonical)
        if alias_id is None or canon_id is None:
            # 别名实体不存在：仅保证别名映射被登记（若规范实体存在）
            if canon_id is not None:
                conn.execute(
                    "INSERT OR IGNORE INTO entity_aliases(entity_id, alias) VALUES(?,?)",
                    (canon_id, alias_e),
                )
            continue
        if alias_id == canon_id:
            continue
        # 规范实体存在：合并域名，再把引用迁过去，最后删除别名行
        a = conn.execute("SELECT domains FROM official_sites WHERE id=?", (alias_id,)).fetchone()
        c = conn.execute("SELECT domains FROM official_sites WHERE id=?", (canon_id,)).fetchone()
        merged, seen = [], set()
        for d in json.loads(a["domains"] or "[]") + json.loads(c["domains"] or "[]"):
            if d and d not in seen:
                seen.add(d)
                merged.append(d)
        conn.execute(
            "UPDATE official_sites SET domains=? WHERE id=?",
            (json.dumps(merged), canon_id),
        )
        for sql in remap_sqls:
            conn.execute(sql, (canon_id, alias_id))
        conn.execute("DELETE FROM official_sites WHERE id=?", (alias_id,))
        # 登记别名映射（便于搜索；幂等）
        conn.execute(
            "INSERT OR IGNORE INTO entity_aliases(entity_id, alias) VALUES(?,?)",
            (canon_id, alias_e),
        )


def seed_official_sites():
    # entity -> row(dict), so we can backfill empty org/intro on existing rows
    existing = {r["entity"]: r for r in list_official_sites()}
    conn = get_conn()
    added = 0
    for entity, domains, note, org, intro in _SEED_OFFICIAL_SITES:
        if entity in existing:
            row = existing[entity]
            # 仅回填 org/intro 为空的历史行；用户已填的绝不覆盖
            if not (row.get("org") or row.get("intro")):
                conn.execute(
                    "UPDATE official_sites SET org=?, intro=? WHERE entity=?",
                    (org, intro, entity),
                )
            continue
        conn.execute(
            "INSERT INTO official_sites(entity, domains, note, org, intro) VALUES(?,?,?,?,?)",
            (entity, json.dumps(list(domains)), note, org, intro),
        )
        added += 1
    # 子产品 / 项目：按 (entity, name) 幂等，已存在的不重复
    sub_existing = {(s["entity"], s["name"]) for s in list_official_subdomains()}
    for entity, name, url, kind, intro in _SEED_OFFICIAL_SUBDOMAINS:
        if (entity, name) in sub_existing:
            continue
        eid = _eid(conn, entity)
        if eid is None:
            continue
        conn.execute(
            "INSERT INTO official_subdomains(entity_id, name, url, kind, intro) VALUES(?,?,?,?,?)",
            (eid, name, url, kind, intro),
        )
        added += 1
    # 合并历史上重复建行的实体，并预置别名映射（幂等）
    consolidate_known_aliases(conn)
    for entity, alias in _SEED_ALIASES:
        eid = _eid(conn, entity)
        if eid is not None:
            conn.execute(
                "INSERT OR IGNORE INTO entity_aliases(entity_id, alias) VALUES(?,?)",
                (eid, alias),
            )
    conn.commit()
    conn.close()
    return added


def seed_llm_categories():
    """幂等地创建 LLM 厂商类目层次：llm_provider（父）→ 聚合平台 / 模型厂商（子，均继承自 llm_provider）。"""
    parent = create_category("llm_provider", "LLM 厂商（API 提供方）")
    child_agg = create_category("聚合平台", "聚合多家模型 API 的中间平台（如硅基流动）")
    child_mf = create_category("模型厂商", "自研大模型的厂商（如 OpenAI、DeepSeek）")
    # 建立继承关系（幂等：已存在则跳过）
    for child_id in (child_agg, child_mf):
        try:
            add_category_relation(parent, child_id, "inherit")
        except ValueError:
            pass  # 已存在，跳过
