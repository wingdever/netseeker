"""Split extracted article text into candidate factual sentences ("claims")."""
import re


def split_sentences(text, min_len=12):
    """Language-agnostic sentence splitter.

    Splits on Chinese punctuation (。！？) and newlines first, then on English
    sentence boundaries ('. ' followed by a capital/digit). Keeps only
    reasonably long lines as candidate claims.
    """
    text = re.sub(r"[ \t]+", " ", text or "")
    raw = re.split(r"(?<=[。！？!?])\s*|\n+", text)
    out = []
    for seg in raw:
        seg = seg.strip()
        if not seg:
            continue
        # English sentence split
        for s in re.split(r"(?<=[.])\s+(?=[A-Z0-9])", seg):
            s = s.strip()
            if len(s) >= min_len:
                out.append(s)
    return out
