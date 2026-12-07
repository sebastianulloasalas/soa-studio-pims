"""Cliente mínimo de la API REST de Gemini (sin SDK, solo httpx)."""
import asyncio
import logging

import httpx

from .config import settings

log = logging.getLogger("soa.llm")
BASE = "https://generativelanguage.googleapis.com/v1beta"


def configured() -> bool:
    return bool(settings.gemini_key)


def _contents(history: list[dict] | None, prompt: str) -> list[dict]:
    """Turnos previos (user/model) + la consulta actual; Gemini exige empezar por «user» y alternar roles."""
    turns: list[dict] = []
    for h in history or []:
        role = "model" if h["role"] == "model" else "user"
        text = str(h["text"])[:700]
        if turns and turns[-1]["role"] == role:
            turns[-1]["parts"][0]["text"] += "\n" + text
        elif turns or role == "user":
            turns.append({"role": role, "parts": [{"text": text}]})
    if turns and turns[-1]["role"] == "user":
        turns[-1]["parts"][0]["text"] += "\n" + prompt
    else:
        turns.append({"role": "user", "parts": [{"text": prompt}]})
    return turns


async def generate(system: str, prompt: str, max_tokens: int = 900, json_mode: bool = False, history: list[dict] | None = None, temperature: float = 0.2) -> str | None:
    """Devuelve el texto generado o None si no hay clave o la llamada falla (el llamador usa su fallback)."""
    if not configured():
        return None
    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": _contents(history, prompt),
        "generationConfig": {"temperature": temperature, "maxOutputTokens": max_tokens},
    }
    if json_mode:
        body["generationConfig"]["responseMimeType"] = "application/json"
    url = f"{BASE}/models/{settings.gemini_model}:generateContent"
    headers = {"x-goog-api-key": settings.gemini_key}
    for attempt in range(2):
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                r = await client.post(url, json=body, headers=headers)
            if r.status_code in (429, 500, 503) and attempt == 0:
                await asyncio.sleep(1.5)
                continue
            r.raise_for_status()
            parts = r.json()["candidates"][0]["content"]["parts"]
            text = "".join(p.get("text", "") for p in parts).strip()
            return text or None
        except Exception as exc:  # noqa: BLE001 - degradación controlada
            log.warning("Gemini no disponible: %s", type(exc).__name__)
            return None
    return None
