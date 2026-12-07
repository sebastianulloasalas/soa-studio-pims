"""Recuperación semántica: embeddings locales (gratis) o Gemini, y almacén vectorial en memoria."""
import logging
import re
import threading
import zlib

import httpx
import numpy as np

from .config import settings
from .llm import BASE
from .textutil import find_control_ids, tokenize

log = logging.getLogger("soa.rag")


class LocalEmbedder:
    """TF-IDF con hashing (unigramas + bigramas). Sin descargas ni claves."""

    name = "local-hash-tfidf"
    dim = 4096

    def __init__(self):
        self.idf = np.ones(self.dim, dtype=np.float32)

    def _counts(self, text: str) -> np.ndarray:
        toks = tokenize(text)
        feats = toks + [f"{a}_{b}" for a, b in zip(toks, toks[1:])]
        v = np.zeros(self.dim, dtype=np.float32)
        for f in feats:
            v[zlib.crc32(f.encode()) % self.dim] += 1
        return v

    def fit(self, texts: list[str]) -> None:
        df = np.zeros(self.dim, dtype=np.float32)
        for t in texts:
            df += self._counts(t) > 0
        self.idf = (np.log((1 + len(texts)) / (1 + df)) + 1).astype(np.float32)

    def embed(self, texts: list[str], kind: str = "doc") -> np.ndarray:
        out = np.zeros((len(texts), self.dim), dtype=np.float32)
        for i, t in enumerate(texts):
            c = self._counts(t)
            c = np.where(c > 0, 1 + np.log(np.maximum(c, 1)), 0) * self.idf
            n = np.linalg.norm(c)
            out[i] = c / n if n else c
        return out


class GeminiEmbedder:
    def __init__(self):
        self.model = settings.gemini_embed_model
        self.name = f"gemini:{self.model}"

    def embed(self, texts: list[str], kind: str = "doc") -> np.ndarray:
        task = "RETRIEVAL_DOCUMENT" if kind == "doc" else "RETRIEVAL_QUERY"
        vecs: list[list[float]] = []
        for i in range(0, len(texts), 90):
            body = {"requests": [{"model": f"models/{self.model}", "content": {"parts": [{"text": t[:6000]}]},
                                  "taskType": task} for t in texts[i:i + 90]]}
            r = httpx.post(f"{BASE}/models/{self.model}:batchEmbedContents", json=body,
                           headers={"x-goog-api-key": settings.gemini_key}, timeout=60)
            r.raise_for_status()
            vecs += [e["values"] for e in r.json()["embeddings"]]
        a = np.array(vecs, dtype=np.float32)
        return a / (np.linalg.norm(a, axis=1, keepdims=True) + 1e-9)


class Retriever:
    def __init__(self):
        self.chunks: list[dict] = []
        self.toks: list[set] = []
        self.mat = np.zeros((0, 1), dtype=np.float32)
        self.embedder = LocalEmbedder()
        self.lock = threading.RLock()

    @property
    def embedder_name(self) -> str:
        return self.embedder.name

    def _build_local(self, texts):
        emb = LocalEmbedder()
        emb.fit(texts)
        return emb, emb.embed(texts)

    def build(self, chunks: list[dict]) -> None:
        with self.lock:
            texts = [c["text"] for c in chunks]
            emb, mat = None, None
            if settings.embeddings_backend == "gemini" and settings.gemini_key and texts:
                try:
                    emb = GeminiEmbedder()
                    mat = emb.embed(texts, "doc")
                except Exception as exc:  # noqa: BLE001
                    log.warning("Embeddings Gemini fallaron (%s); se usa el modo local", type(exc).__name__)
                    emb = None
            if emb is None:
                emb, mat = self._build_local(texts)
            self.chunks, self.embedder, self.mat = chunks, emb, mat
            self.toks = [set(tokenize(t)) for t in texts]

    def by_control(self, cid: str) -> dict | None:
        return next((c for c in self.chunks if c.get("control_id") == cid and c["kind"] == "control"), None)

    def search(self, query: str, k: int = 6) -> list[tuple[dict, float]]:
        with self.lock:
            if not self.chunks:
                return []
            try:
                q = self.embedder.embed([query], "query")[0]
            except Exception:  # noqa: BLE001 - degradar a local
                self.embedder, self.mat = self._build_local([c["text"] for c in self.chunks])
                q = self.embedder.embed([query], "query")[0]
            scores = self.mat @ q
            forced = {i for i, c in enumerate(self.chunks)
                      if c.get("control_id") and c["kind"] == "control"
                      and c["control_id"] in find_control_ids(query)}
            order = list(np.argsort(-scores)[: k * 2])
            top = float(scores[order[0]]) if order else 0.0
            floor = max(0.05 if self.embedder.name.startswith("local") else 0.35, 0.45 * top)
            qt = set(tokenize(query))
            lexical = self.embedder.name.startswith("local")  # evita falsos positivos por colisión de hash
            picked = [i for i in order if scores[i] >= floor and i not in forced and (not lexical or qt & self.toks[i])]
            idx = (sorted(forced) + picked)[:k]
            return [(self.chunks[i], float(scores[i])) for i in idx]


# Un recuperador por proyecto; `retriever` delega en el del proyecto activo (el resto del código no cambia).
_retrievers: dict[int, Retriever] = {}
_builder = None
_blk = threading.Lock()


def set_builder(fn) -> None:
    global _builder
    _builder = fn


def get_retriever(pid: int) -> Retriever:
    with _blk:
        r = _retrievers.get(pid)
        if r is None:
            r = Retriever()
            r.build(_builder(pid) if _builder else [])
            _retrievers[pid] = r
        return r


def reset(pid: int | None = None) -> None:
    with _blk:
        if pid is None:
            _retrievers.clear()
        else:
            _retrievers.pop(pid, None)


class _RetrieverProxy:
    def __getattr__(self, name):
        from .project import current_id

        return getattr(get_retriever(current_id()), name)


retriever = _RetrieverProxy()



# ---------- Ingesta de documentos ----------
HEAD = "§§ "  # marca interna de título; no se guarda en el texto del fragmento
def extract_text(filename: str, data: bytes) -> list[tuple[int | None, str]]:
    name = filename.lower()
    if name.endswith(".xlsx"):
        from io import BytesIO

        from openpyxl import load_workbook

        workbook = load_workbook(BytesIO(data), read_only=True, data_only=True)
        try:
            sheets = []
            for sheet in workbook.worksheets:
                lines = [f"{HEAD}Hoja «{sheet.title}»"]
                for number, row in enumerate(sheet.values, 1):
                    cells = [" ".join(str(value).split()) if value is not None else "" for value in row]
                    while cells and not cells[-1]:
                        cells.pop()
                    if cells:
                        lines.append(f"Fila {number}: " + " | ".join(cells))
                if len(lines) > 1:
                    sheets.append((None, "\n\n".join(lines)))
            return sheets
        finally:
            workbook.close()
    if name.endswith(".pdf"):
        from io import BytesIO

        from pypdf import PdfReader

        reader = PdfReader(BytesIO(data))
        return [(i + 1, p.extract_text() or "") for i, p in enumerate(reader.pages)]
    if name.endswith(".docx"):
        from io import BytesIO

        import docx

        from docx.table import Table
        from docx.text.paragraph import Paragraph

        d = docx.Document(BytesIO(data))
        blocks: list[str] = []
        for el in d.element.body.iterchildren():  # párrafos y tablas en su orden original
            if el.tag.endswith("}p"):
                para = Paragraph(el, d)
                t = para.text.strip()
                if t:
                    sty = (para.style.name if para.style is not None else "") or ""
                    numbered = bool(re.match(r"^(\d+(\.\d+)*\.?|[A-Z]\.\d+(\.\d+)*)\s+[A-Za-zÁÉÍÓÚÑ¿]", t)) and len(t) < 100 and not t.endswith((".", ":", ";")) and not re.search(r"\s\d{1,3}$", t)  # sin líneas de índice («1. Objetivo … 3»)
                    is_head = sty.lower().startswith(("heading", "título", "titulo", "title")) or numbered
                    blocks.append(f"{HEAD}{t}" if is_head and len(t) < 160 else t)
            elif el.tag.endswith("}tbl"):
                for row in Table(el, d).rows:
                    cells: list[str] = []
                    for cell in row.cells:
                        tx = re.sub(r"\s+", " ", cell.text).strip()
                        if tx and (not cells or cells[-1] != tx):
                            cells.append(tx)
                    if cells:
                        blocks.append(" | ".join(cells))
        return [(None, "\n\n".join(blocks))]
    if name.endswith((".txt", ".md")):
        txt = data.decode("utf-8", errors="ignore")
        if name.endswith(".md"):  # los títulos «# …» marcan la sección de cada fragmento
            txt = re.sub(r"(?m)^#{1,6}\s+(.+)$", lambda m: f"\n\n{HEAD}{m.group(1).strip()}\n\n", txt)
        return [(None, txt)]
    raise ValueError("Formato no soportado (usa XLSX, PDF, DOCX, TXT o MD)")


def chunk_text(text: str, size: int = 900, overlap: int = 150) -> list[str]:
    paras = [re.sub(r"\s+", " ", p).strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    out, cur = [], ""
    for p in paras:
        while len(p) > size:  # párrafos muy largos: cortar en oraciones
            cut = p.rfind(". ", 0, size)
            cut = cut + 1 if cut > size // 2 else size
            piece, p = p[:cut], p[cut:].strip()
            if cur:
                out.append(cur)
                cur = ""
            out.append(piece)
        if len(cur) + len(p) + 1 > size and cur:
            out.append(cur)
            cur = cur[-overlap:] + " " + p
        else:
            cur = f"{cur} {p}".strip()
    if cur:
        out.append(cur)
    return [c for c in out if len(c) > 40]


def chunk_sections(text: str, size: int = 900, overlap: int = 150) -> list[tuple[str, str]]:
    """Como chunk_text, pero devuelve (sección, texto). Un título abre fragmento nuevo, así cada fragmento pertenece a una sola sección."""
    paras: list[tuple[str, str, bool]] = []
    sec = ""
    for raw in re.split(r"\n\s*\n", text):
        p = re.sub(r"\s+", " ", raw).strip()
        if not p:
            continue
        head = p.startswith(HEAD.strip())
        if head:
            p = p[len(HEAD.strip()):].strip()
            sec = p[:140]
        paras.append((sec, p, head))
    out: list[tuple[str, str]] = []
    cur, cur_sec = "", ""
    for sec, p, head in paras:
        if head and cur:
            out.append((cur_sec, cur))
            cur = ""
        while len(p) > size:
            cut = p.rfind(". ", 0, size)
            cut = cut + 1 if cut > size // 2 else size
            piece, p = p[:cut], p[cut:].strip()
            if cur:
                out.append((cur_sec, cur))
                cur = ""
            out.append((sec, piece))
        if len(cur) + len(p) + 1 > size and cur:
            out.append((cur_sec, cur))
            cur, cur_sec = cur[-overlap:] + " " + p, sec
        else:
            if not cur:
                cur_sec = sec
            cur = f"{cur} {p}".strip()
    if cur:
        out.append((cur_sec, cur))
    return [(s, c) for s, c in out if len(c) > 20]
