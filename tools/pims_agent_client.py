"""Smoke client for the existing SoA Studio agent HTTP API (loopback only)."""

from __future__ import annotations

import argparse
import ipaddress
import json
import os
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen


def _local_base_url(value: str) -> str:
    parsed = urlsplit(value)
    host = parsed.hostname or ""
    try:
        is_loopback = ipaddress.ip_address(host).is_loopback
    except ValueError:
        is_loopback = host.lower() == "localhost"
    if parsed.scheme != "http" or not is_loopback or parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("Solo se permiten URLs HTTP locales (localhost o dirección loopback), sin credenciales ni query")
    if parsed.path not in ("", "/"):
        raise ValueError("La URL base no debe incluir una ruta")
    return value.rstrip("/")


def _request(base_url: str, path: str, token: str, project: str, *, payload: dict | None = None, timeout: int = 30):
    headers = {"Authorization": f"Bearer {token}", "X-Project": project, "Accept": "application/json"}
    data = None
    method = "GET"
    if payload is not None:
        method = "POST"
        headers["Content-Type"] = "application/json"
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = Request(f"{base_url}{path}", data=data, headers=headers, method=method)
    try:
        with urlopen(req, timeout=timeout) as response:
            raw = response.read().decode("utf-8")
            result = json.loads(raw) if raw else None
            return response.status, result
    except HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            detail = json.loads(raw)
        except json.JSONDecodeError:
            detail = raw
        return exc.code, detail


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Prueba local de GET catalog y POST run; solo permite loopback.")
    parser.add_argument("--base-url", default=os.getenv("SOA_AGENT_URL", "http://127.0.0.1:8000"))
    parser.add_argument("--project", default=os.getenv("SOA_PROJECT", "1"), help="ID actual de proyecto (X-Project)")
    parser.add_argument("--catalog", action="store_true", help="Consultar GET /api/agent/catalog")
    parser.add_argument("--goal", help="Meta para POST /api/agent/run (3 a 500 caracteres)")
    parser.add_argument("--skill", help="Skill existente opcional")
    parser.add_argument("--params", default="{}", help="Objeto JSON con parámetros del skill")
    parser.add_argument("--allow-write", action="store_true", help="Confirma que aceptas posibles escrituras hechas por el skill")
    parser.add_argument("--timeout", type=int, default=120, help="Timeout HTTP en segundos")
    args = parser.parse_args(argv)

    token = os.getenv("SOA_AGENT_TOKEN", "").strip()
    if not token:
        parser.error("define SOA_AGENT_TOKEN con un token JWT local de SoA Studio")
    if not args.catalog and args.goal is None:
        parser.error("indica --catalog, --goal o ambos")
    if args.goal is not None and not args.allow_write:
        parser.error("POST /api/agent/run puede ejecutar herramientas que escriben; confirma con --allow-write")
    if args.goal is not None and not 3 <= len(args.goal.strip()) <= 500:
        parser.error("--goal debe tener entre 3 y 500 caracteres")
    try:
        base_url = _local_base_url(args.base_url)
        params = json.loads(args.params)
        if not isinstance(params, dict):
            raise ValueError("--params debe ser un objeto JSON")
    except ValueError as exc:
        parser.error(str(exc))

    calls = []
    if args.catalog:
        calls.append(("catalog", "/api/agent/catalog", None))
    if args.goal is not None:
        payload = {"goal": args.goal, "skill": args.skill, "params": params}
        calls.append(("run", "/api/agent/run", payload))

    failed = False
    for name, path, payload in calls:
        try:
            status, body = _request(base_url, path, token, str(args.project), payload=payload, timeout=args.timeout)
        except (OSError, URLError, TimeoutError, json.JSONDecodeError) as exc:
            print(f"[{name}] error de comunicación: {exc}", file=sys.stderr)
            failed = True
            continue
        print(json.dumps({"call": name, "http_status": status, "body": body}, ensure_ascii=False, indent=2))
        if not 200 <= status < 300:
            failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
