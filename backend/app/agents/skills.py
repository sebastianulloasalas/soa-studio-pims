"""Carga y selección de skills. Un skill es un .md con frontmatter YAML (activación, parámetros, pasos) + descripción."""
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

import yaml

from .registry import AGENTS
from .tools import TOOLS

SKILLS_DIR = Path(__file__).resolve().parent.parent / "skills"
DEFAULT_SKILL = "consulta-normativa"
DOMAIN_WORDS = {"organizacional": "organizacional", "organizacionales": "organizacional", "personas": "personas",
                "fisico": "fisico", "fisicos": "fisico", "tecnologico": "tecnologico", "tecnologicos": "tecnologico", "tecnologia": "tecnologico"}


def fold(s: str) -> str:
    return "".join(ch for ch in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(ch) != "Mn")


def _validate(sk: dict, known: set[str]) -> None:
    for st in sk["steps"]:
        if "skill" in st:
            if st["skill"] not in known:
                raise ValueError(f"{sk['name']}: sub-skill desconocido {st['skill']}")
            continue
        ag, tool = st.get("agent"), st.get("tool")
        if ag not in AGENTS or tool not in TOOLS:
            raise ValueError(f"{sk['name']}: agente o herramienta desconocidos en el paso {st.get('id')}")


@lru_cache(maxsize=1)
def load_all() -> dict[str, dict]:
    out: dict[str, dict] = {}
    for p in sorted(SKILLS_DIR.glob("*.md")):
        m = re.match(r"^---\n(.*?)\n---\n(.*)$", p.read_text(encoding="utf-8"), re.S)
        if not m:
            raise ValueError(f"{p.name}: falta el frontmatter")
        meta = yaml.safe_load(m.group(1))
        meta["doc"] = m.group(2).strip()
        meta.setdefault("params", {})
        meta["triggers"] = [str(t) for t in meta["triggers"]]
        out[meta["name"]] = meta
    for sk in out.values():
        _validate(sk, set(out))
    return out


def catalog() -> list[dict]:
    return [{"name": s["name"], "title": s["title"], "description": s["description"], "triggers": s["triggers"], "params": s["params"],
             "steps": [{"id": st["id"], "title": st.get("title", st["id"]), "agent": st.get("agent"), "tool": st.get("tool"),
                        "skill": st.get("skill"), "for_each": st.get("for_each")} for st in s["steps"]]} for s in load_all().values()]


def pick(goal: str) -> tuple[str, float]:
    """Activación por disparadores: gana el skill con más coincidencias (las frases largas pesan más)."""
    g = fold(goal)
    best, score = DEFAULT_SKILL, 0.0
    for name, sk in load_all().items():
        if name == DEFAULT_SKILL:
            continue
        s = sum(1 + 0.5 * len(t.split()) for t in map(fold, sk["triggers"]) if t in g)
        if s > score:
            best, score = name, s
    return best, score


def extract_params(goal: str, skill: dict, given: dict | None = None) -> dict:
    p = dict(skill.get("params") or {})
    g = fold(goal)
    for w in re.findall(r"[a-z]+", g):
        if w in DOMAIN_WORDS and "domain" in p:
            p["domain"] = DOMAIN_WORDS[w]
    m = re.search(r"(?:top|primer[oa]s?|principales)\s*(\d{1,2})|(\d{1,2})\s*(?:brechas|controles)", g)
    if m and "limit" in p:
        p["limit"] = max(1, min(int(m.group(1) or m.group(2)), 10))
    for k, v in (given or {}).items():
        if k in p:
            p[k] = v
    p["goal"] = goal
    return p
