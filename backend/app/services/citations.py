"""Citas exactas: de qué documento, sección, página y fragmento sale cada dato, con el extracto textual."""
import re

from ..textutil import tokenize

_SENT = re.compile(r"(?<=[.;:!?])\s+|\s\|\s")


def best_excerpt(text: str, query: str, maxlen: int = 300) -> str:
    """Pasaje textual (sin reescribir) del fragmento que mejor responde a la consulta."""
    text = re.sub(r"\s+", " ", text or "").strip()
    if len(text) <= maxlen:
        return text
    sents = [s.strip() for s in _SENT.split(text) if s.strip()]
    qt = set(tokenize(query))
    scored = [(len(qt & set(tokenize(s))), i) for i, s in enumerate(sents)]
    best = max(scored, key=lambda t: (t[0], -t[1]))[1] if scored and max(scored)[0] else 0
    out, i = sents[best], best + 1
    while i < len(sents) and len(out) + len(sents[i]) + 1 <= maxlen:
        out += " " + sents[i]
        i += 1
    if len(out) > maxlen:
        out = out[:maxlen].rsplit(" ", 1)[0] + "…"
    return (("… " if best > 0 else "") + out + ("…" if i < len(sents) and not out.endswith("…") else "")).strip()


def matched_terms(excerpt: str, query: str) -> list[str]:
    qt = set(tokenize(query))
    words = dict.fromkeys(w for w in re.findall(r"\w{4,}", excerpt) if set(tokenize(w)) & qt)
    return list(words)[:12]


def source_payload(i: int, chunk: dict, score: float, query: str) -> dict:
    ex = best_excerpt(chunk["text"], query)
    return {"label": f"S{i}", "kind": chunk["kind"], "title": chunk["title"], "ref": chunk["ref"], "control_id": chunk["control_id"],
            "summary": chunk["summary"], "snippet": chunk["text"][:320], "score": round(score, 3),
            "doc": chunk.get("doc", ""), "location": chunk.get("location") or chunk["ref"], "section": chunk.get("section", ""),
            "page": chunk.get("page"), "frag": chunk.get("frag"), "nfrag": chunk.get("nfrag"), "doc_id": chunk.get("doc_id"), "ord": chunk.get("ord"),
            "excerpt": ex, "terms": matched_terms(ex, query), "text": chunk["text"][:1400]}
