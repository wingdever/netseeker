"""Build a human-readable Markdown investigation report from a job's stored data.

The report summarizes: overall credibility, source inventory, and each
cross-source "claim" with its support count / credibility / official confirmation.
It is the backend half of the "导出调查报告" feature; the frontend downloads
the Markdown produced here via /api/jobs/{id}/report.
"""
import json


def _loads(value, default):
    if value is None:
        return default
    if isinstance(value, str):
        try:
            v = json.loads(value)
            return v if v is not None else default
        except Exception:
            return default
    return value


def _label(v):
    if v >= 0.6:
        return "高"
    if v >= 0.15:
        return "低/单方"
    return "未交叉验证"


def build_markdown(data):
    """data: the dict returned by db.jobs.get_job(job_id)."""
    job = data.get("job", {}) or {}
    sources = data.get("sources", []) or []
    claims = data.get("claims", []) or []

    topic = job.get("topic", "")
    overall = job.get("overall_score") or 0.0
    overall_pct = round(overall * 100)
    created = job.get("created_at", "") or ""
    finished = job.get("finished_at", "") or ""
    num = job.get("num_sources", len(sources))
    relevant_count = job.get("relevant_count")
    off_topic_count = job.get("off_topic_count")

    lines = []
    lines.append("# 🔎 跨源信息认证报告")
    lines.append("")
    lines.append(f"**话题**：{topic}")
    lines.append(f"**整体可信度**：{overall_pct}% （评分 {overall:.3f}，0~1 越高表示被越多独立来源印证）")
    lines.append(f"**目标来源数**：{num}　**实际抓取到**：{len(sources)}")
    if created:
        lines.append(f"**创建时间**：{created}")
    if finished:
        lines.append(f"**完成时间**：{finished}")
    lines.append("")
    lines.append("---")
    lines.append("")

    # ---- overview ----
    relevant = [c for c in claims if c.get("relevant") != 0]
    off_topic = [c for c in claims if c.get("relevant") == 0]
    high = [c for c in relevant if c.get("credibility", 0) >= 0.6]
    low = [c for c in relevant if c.get("credibility", 0) < 0.6]
    lines.append("## 一、可信度概览")
    lines.append("")
    lines.append(f"- 跨源说法总数：**{len(claims)}** 条（其中与话题相关 **{len(relevant)}** 条，离题 {len(off_topic)} 条）")
    lines.append(f"- 高可信（≥3 独立来源或官方印证）：**{len(high)}** 条")
    lines.append(f"- 低可信 / 仅单方来源：**{len(low)}** 条")
    if off_topic_count:
        lines.append(f"- ⚠️ 离题说法：**{off_topic_count}** 条（已剔除出整体可信度评分，仅作留存参考）")
    lines.append("")
    lines.append("> 说明：整体可信度只统计「与话题相关」的说法，离题聚类不参与评分。")
    lines.append("> 可信度衡量的是「该说法被多少独立域名印证」，并不等同于判定真假。")
    lines.append("> 仅单方来源的说法 = 暂未交叉验证，不代表错误。")
    lines.append("")
    lines.append("---")
    lines.append("")

    # ---- sources ----
    lines.append(f"## 二、信息来源（{len(sources)}）")
    lines.append("")
    if sources:
        lines.append("| 域名 | 标题 | 类型 | 状态 | 句子数 |")
        lines.append("| --- | --- | --- | --- | --- |")
        for s in sources:
            domain = s.get("domain", "")
            title = (s.get("title") or s.get("url") or "").replace("|", "/")
            kind = "官方" if s.get("kind") == "official" else "第三方"
            status = s.get("status", "")
            cnt = s.get("sentence_count", 0)
            lines.append(f"| {domain} | {title} | {kind} | {status} | {cnt} |")
    else:
        lines.append("_本次任务未抓取到任何来源。_")
    lines.append("")
    lines.append("---")
    lines.append("")

    # ---- claims ----
    relevant = [c for c in claims if c.get("relevant") != 0]
    off_topic = [c for c in claims if c.get("relevant") == 0]

    lines.append("## 三、跨源说法与可信度（仅话题相关部分）")
    lines.append("")
    if not relevant:
        lines.append("_未能从来源中提取到与话题相关的可对比说法。"
                     "若离题说法较多，见下方「离题说法」一节。_")
        lines.append("")
    else:
        for i, c in enumerate(relevant, 1):
            text = c.get("text", "").replace("\n", " ").strip()
            cred = c.get("credibility", 0) or 0
            label = _label(cred)
            sup = c.get("support_count", 0) or 0
            official = c.get("official_confirmed", 0)
            rel = c.get("relevance")
            off_domains = _loads(c.get("official_domains"), [])
            domains = _loads(c.get("domains"), [])
            tp = [d for d in domains if d not in off_domains]

            if official:
                badge = "✅ 官方印证"
            elif cred >= 0.6:
                badge = "🟢 高可信"
            elif cred >= 0.15:
                badge = "🟡 低/单方"
            else:
                badge = "🔴 未交叉验证"

            rel_txt = f"　相关性 {rel:.2f}" if isinstance(rel, (int, float)) else ""
            lines.append(f"### {i}. {badge}　可信度 {cred:.2f}（{label}）{rel_txt}")
            lines.append("")
            lines.append(f"> {text}")
            lines.append("")
            lines.append(f"- 支持来源数：**{sup}** 个独立内容源（已对镜像/转载去重）")
            if off_domains:
                lines.append(f"- 官方印证来源：{', '.join(off_domains)}")
            if tp:
                lines.append(f"- 提及域名：{', '.join(tp)}")
            lines.append("")

    # off-topic (kept for transparency, excluded from scoring)
    if off_topic:
        lines.append("---")
        lines.append("")
        lines.append(f"## 四、离题说法（{len(off_topic)} 条，已剔除出可信度评分）")
        lines.append("")
        lines.append("> 以下聚类与话题的相关度低于阈值（多为搜索返回的无关镜像/SEO 页），"
                     "不参与整体可信度计算，仅作留存。")
        lines.append("")
        for i, c in enumerate(off_topic, 1):
            text = c.get("text", "").replace("\n", " ").strip()
            rel = c.get("relevance")
            rel_txt = f"　相关性 {rel:.2f}" if isinstance(rel, (int, float)) else ""
            lines.append(f"### {i}. 🔇 离题{rel_txt}")
            lines.append("")
            lines.append(f"> {text}")
            lines.append("")

    if not off_topic:
        lines.append("---")
        lines.append("")

    lines.append("---")
    lines.append("")
    lines.append("## 五、方法论与局限")
    lines.append("")
    lines.append("- **跨源聚类**：所有来源的句子做字符 n-gram TF-IDF 向量化并贪心聚类，"
                 "同一聚类的句子视为同一「说法」。")
    lines.append("- **话题相关性过滤**：每个聚类会与其话题向量做余弦相似度比较，"
                 "低于阈值的离题聚类（如搜索引擎误返回字典/SEO 镜像页）会被标记并剔除出整体可信度评分，"
                 "避免「无关内容被多个镜像站重复 → 误判为高度共识」的假阳性。")
    lines.append("- **镜像/转载去重**：统计支持来源时，内容高度雷同（Jaccard 相似度 > 0.70）的多个域名"
                 "只计为 1 个独立内容源，防止转载网络虚增信源数。")
    lines.append("- **可信度评分**：支持的独立内容源越多越可信（≥3 源=1.0 / 2 源=0.6 / 1 源=0.15）；"
                 "若有官方来源印证，则不低于 0.85。")
    lines.append("- **整体可信度**：仅对「话题相关」说法按支持数加权求平均。")
    lines.append("- **官网核验轨道**：仅当用户在「官网登记表」登记实体，或自动解析到的官方域名非聚合/百科类站点时才启用；"
                 "百度百科、知乎、维基等不会被当作官方来源。")
    lines.append("- **局限**：当前仅做「印证程度」评估，未做语义级矛盾检测（即 A 说有 / B 说无 的冲突"
                 "尚未自动识别）；相似度/相关性阈值、单源句子上限等参数可调。")
    lines.append("- **数据来源**：默认 Bing 搜索 + 官网核验轨道；凭证/官网登记表见应用内对应面板。")
    lines.append("")
    lines.append(f"_本报告由 NetSeeker Verifier 自动生成。_")

    return "\n".join(lines)
