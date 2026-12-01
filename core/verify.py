"""Cross-source verification via TF-IDF cosine clustering (no heavy ML models).

Each topic yields sentences from two kinds of sources:
  - "thirdparty": open web results for the topic
  - "official":    pages from the entity's official site (the 官网核验 track)

We turn every sentence into a character n-gram TF-IDF vector (language-agnostic,
works for Chinese and English), then greedily cluster similar sentences. A
cluster = one "claim".

Two guardrails keep the credibility score honest:

1. Topic relevance: a claim's representative vector is compared (cosine) to a
   vector built from the *topic*. Clusters that barely overlap the topic
   (e.g. Bing returning dictionary pages for the character "各" when the topic
   was "各大 AI ...") are flagged `relevant=False`, given a low credibility
   floor, and EXCLUDED from the overall score — this kills "fake consensus"
   where many mirror sites repeat irrelevant text and look like broad agreement.

2. Mirror / duplicate-source dedup: when counting how many distinct domains
   support a claim, we only count a domain if its sentences are not near-identical
   to an already-counted domain. Reprint/mirror networks (zdic + hanyuguoxue +
   hancibao ... all parroting the same text) therefore count as ONE origin
   instead of seven — the other half of curing fake consensus.

Credibility combines:
  - how many DISTINCT content-origins (after dedup) support it
  - whether an OFFICIAL source also states it
"""
import math

# cosine between a claim's vec and the topic vec below this => off-topic
DEFAULT_RELEVANCE_THRESHOLD = 0.06
# credibility assigned to off-topic claims (kept low, excluded from overall)
OFF_TOPIC_FLOOR = 0.05
# Jaccard similarity between two domains' token-unions above this => same origin
MIRROR_JACCARD = 0.70


def _tokenize(s):
    s = "".join(ch for ch in s if ch.isalnum() or "\u4e00" <= ch <= "\u9fff")
    grams = set()
    for i in range(len(s)):
        grams.add(s[i])
        if i + 1 < len(s):
            grams.add(s[i : i + 2])
        if i + 2 < len(s):
            grams.add(s[i : i + 3])
    return grams


def _vec_from_tokens(toks, idf):
    tf = {}
    for t in toks:
        tf[t] = tf.get(t, 0) + 1
    norm = math.sqrt(sum((tf[t] * idf.get(t, 0.0)) ** 2 for t in tf)) or 1.0
    return {t: (tf[t] * idf.get(t, 0.0)) / norm for t in tf}


class Verifier:
    def __init__(self, similarity_threshold=0.42, relevance_threshold=DEFAULT_RELEVANCE_THRESHOLD):
        self.threshold = similarity_threshold
        self.rel_thr = relevance_threshold

    def verify(self, items, sentences_per_source=60, topic=None):
        """items: list of {"domain", "sentence", "kind"} (kind in
        {"thirdparty","official"}).

        Returns (claims, overall_score, stats).
          claims - list of dicts with new keys: relevance (float), relevant (bool)
          overall_score - weighted avg over RELEVANT claims only
          stats - {"total","relevant","off_topic"}
        """
        docs = []
        for it in items:
            toks = _tokenize(it["sentence"])
            if len(toks) < 3:
                continue
            docs.append(
                {
                    "domain": it["domain"],
                    "sentence": it["sentence"],
                    "kind": it.get("kind", "thirdparty"),
                    "tokens": toks,
                }
            )
        if not docs:
            return [], 0.0, {"total": 0, "relevant": 0, "off_topic": 0}

        # vocabulary + idf
        vocab = {}
        for d in docs:
            for t in d["tokens"]:
                vocab[t] = vocab.get(t, 0) + 1
        n = len(docs)
        idf = {t: math.log((n + 1) / (c + 1)) + 1.0 for t, c in vocab.items()}

        # tf-idf vectors (L2-normalized)
        vecs = [_vec_from_tokens(d["tokens"], idf) for d in docs]

        # topic vector (only topic tokens present in vocab contribute; if none
        # overlap, topic_vec stays empty and we skip relevance filtering so we
        # never destroy legitimately on-topic results)
        topic_vec = {}
        if topic:
            tt = _tokenize(topic)
            tv = _vec_from_tokens([t for t in tt if t in vocab], idf)
            if tv:
                topic_vec = tv

        # greedy clustering (track domain + kind per sentence for dedup)
        clusters = []
        for d, vec in zip(docs, vecs):
            best_idx, best_sim = None, 0.0
            for ci, cl in enumerate(clusters):
                sim = self._cosine(vec, cl["vec"])
                if sim > best_sim:
                    best_idx, best_sim = ci, sim
            if best_idx is not None and best_sim >= self.threshold:
                cl = clusters[best_idx]
                if d["kind"] == "official":
                    cl["of"].add(d["domain"])
                else:
                    cl["tp"].add(d["domain"])
                cl["items"].append((d["domain"], d["sentence"], d["kind"]))
                merged = dict(cl["vec"])
                for k, v in vec.items():
                    merged[k] = merged.get(k, 0.0) + v
                nn = math.sqrt(sum(v * v for v in merged.values())) or 1.0
                cl["vec"] = {k: v / nn for k, v in merged.items()}
            else:
                clusters.append(
                    {
                        "vec": dict(vec),
                        "tp": {d["domain"]} if d["kind"] != "official" else set(),
                        "of": {d["domain"]} if d["kind"] == "official" else set(),
                        "items": [(d["domain"], d["sentence"], d["kind"])],
                    }
                )

        claims = []
        for cl in clusters:
            support = self._distinct_origins(cl["items"])
            official = sorted(cl["of"])
            rep = max((s for _, s, _ in cl["items"]), key=len)
            relevance = self._cosine(cl["vec"], topic_vec) if topic_vec else 1.0
            relevant = (relevance >= self.rel_thr) if topic_vec else True
            cred = self._score(support, bool(official))
            if not relevant:
                cred = OFF_TOPIC_FLOOR
            claims.append(
                {
                    "text": rep,
                    "support_count": support,
                    "credibility": cred,
                    "official_confirmed": bool(official),
                    "official_domains": official,
                    "domains": sorted(cl["tp"] | cl["of"]),
                    "variants": [s for _, s, _ in cl["items"]][:6],
                    "relevance": round(relevance, 3),
                    "relevant": relevant,
                }
            )

        # relevant claims first (official, then support count, then credibility)
        claims.sort(
            key=lambda c: (-int(c["official_confirmed"]), -int(c["relevant"]),
                           -c["support_count"], -c["credibility"])
        )

        relevant_claims = [c for c in claims if c["relevant"]]
        overall = self._overall(relevant_claims)
        stats = {
            "total": len(claims),
            "relevant": len(relevant_claims),
            "off_topic": len(claims) - len(relevant_claims),
        }
        return claims, overall, stats

    @staticmethod
    def _cosine(a, b):
        if not a or not b:
            return 0.0
        keys = set(a) | set(b)
        return sum(a.get(k, 0.0) * b.get(k, 0.0) for k in keys)

    @staticmethod
    def _jaccard(a, b):
        if not a and not b:
            return 0.0
        union = len(a | b)
        return (len(a & b) / union) if union else 0.0

    def _distinct_origins(self, items):
        """Count third-party domains whose CONTENT is not a near-duplicate of an
        already-counted domain. Mirror/republish networks collapse to one."""
        by_dom = {}
        for dom, sent, kind in items:
            if kind != "official":
                by_dom.setdefault(dom, []).append(_tokenize(sent))
        if not by_dom:
            return 0
        sig = {dom: set().union(*tsets) for dom, tsets in by_dom.items()}
        kept = []
        for dom in sorted(by_dom):
            if any(self._jaccard(sig[dom], sig[k]) > MIRROR_JACCARD for k in kept):
                continue
            kept.append(dom)
        return len(kept)

    @staticmethod
    def _score(support, official):
        base = 0.15
        if support >= 3:
            base = 1.0
        elif support == 2:
            base = 0.6
        # official confirmation is a strong, independent signal
        if official:
            return max(base, 0.85)
        return base

    @staticmethod
    def _overall(claims):
        if not claims:
            return 0.0
        total = wsum = 0.0
        for c in claims:
            w = c["support_count"] + (2 if c["official_confirmed"] else 0)
            total += c["credibility"] * w
            wsum += w
        return round(total / wsum, 3) if wsum else 0.0
