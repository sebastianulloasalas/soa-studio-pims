"""Normalización de texto compartida por el recuperador y el grafo."""
import re
import unicodedata

STOP = set(
    "a al algo como con cual cuales cuando de del donde el ella ellos en entre es esta este esto "
    "la las lo los me mi muy no o para pero por que se si sin sobre su sus te un una uno unas unos "
    "y ya hay son ser debe deben puede pueden seguro segura seguros seguras the of and to in is are for on with how what which "
    "do does i my our".split()
)
GLOSSARY = {
    "backup": "respaldo", "backups": "respaldo", "cloud": "nube", "access": "acceso",
    "password": "contrasena", "passwords": "contrasena", "supplier": "proveedor",
    "suppliers": "proveedor", "vendor": "proveedor", "incident": "incidente",
    "incidents": "incidente", "risk": "riesgo", "threat": "amenaza", "threats": "amenaza",
    "encryption": "cifrado", "logging": "registro", "logs": "registro", "monitoring": "monitoreo",
    "training": "capacitacion", "awareness": "concienciacion", "vulnerability": "vulnerabilidad",
    "vulnerabilities": "vulnerabilidad", "leak": "fuga", "leakage": "fuga", "remote": "remoto",
    "policy": "politica", "policies": "politica", "physical": "fisico", "network": "red",
    "networks": "red", "redes": "red", "change": "cambio", "changes": "cambio",
    "development": "desarrollo", "privacy": "privacidad", "continuity": "continuidad",
    "recovery": "recuperacion", "identity": "identidad", "authentication": "autenticacion",
    "asset": "activo", "assets": "activo", "configuration": "configuracion",
}


def strip_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def _stem(tok: str) -> str:
    if len(tok) > 4 and tok.endswith("s"):
        tok = tok[:-1]
    return tok[:6] if len(tok) > 6 else tok


def tokenize(text: str) -> list[str]:
    out = []
    for tok in re.findall(r"[a-z0-9]+", strip_accents(text.lower())):
        tok = GLOSSARY.get(tok, tok)
        if tok in STOP or (len(tok) < 2 and not tok.isdigit()):
            continue
        out.append(_stem(tok))
    return out


# Identificadores de control: 27001:2022 (5.1–8.34) y Anexo A de 27701:2025 (A.1.2.2, A.3.24…).
CTRL_RE = re.compile(r"\b(?:A\.\d\.\d{1,2}(?:\.\d{1,2})?|[5-8]\.\d{1,2})\b", re.I)


def find_control_ids(text: str) -> list[str]:
    return list(dict.fromkeys(m.upper() for m in CTRL_RE.findall(text or "")))
