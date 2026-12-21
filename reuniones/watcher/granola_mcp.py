#!/usr/bin/env python3
"""Cliente mínimo del MCP de Granola, sin LLM: login por código de dispositivo + llamadas a tools.

Uso:
  python3 granola_mcp.py login                 login único (imprime URL + código y espera)
  python3 granola_mcp.py call <tool> '<json>'  llama una tool y escribe el resultado en stdout

El token vive en ~/.config/granola-watch/token.json (permisos 600, carpeta 700), nunca en una carpeta
sincronizada. GRANOLA_WATCH_CONF cambia la carpeta de config entera (igual que en el detector).
Solo stdlib.
"""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

AUTH = "https://mcp-auth.granola.ai/oauth2"
MCP_URL = "https://mcp.granola.ai/mcp"
CONF = Path(os.environ.get("GRANOLA_WATCH_CONF") or (Path.home() / ".config" / "granola-watch"))
CLIENT_FILE = CONF / "client.json"
TOKEN_FILE = CONF / "token.json"
DEVICE_GRANT = "urn:ietf:params:oauth:grant-type:device_code"


def _post(url, data, headers=None, as_json=False):
    body = json.dumps(data).encode() if as_json else urllib.parse.urlencode(data).encode()
    h = {"Content-Type": "application/json" if as_json else "application/x-www-form-urlencoded",
         "Accept": "application/json"}
    h.update(headers or {})
    req = urllib.request.Request(url, data=body, headers=h, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, dict(r.headers), r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read().decode()


def _save(path, obj):
    """Crea el archivo ya con permisos 600: el token nunca existe con permisos más abiertos."""
    CONF.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(CONF, 0o700)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(json.dumps(obj, indent=1))
    os.chmod(path, 0o600)   # si ya existía con otros permisos


def client_id():
    if CLIENT_FILE.exists():
        return json.loads(CLIENT_FILE.read_text())["client_id"]
    st, _, txt = _post(f"{AUTH}/register", {
        "client_name": "granola-watch (botonera)",
        "grant_types": [DEVICE_GRANT, "refresh_token"],
        "token_endpoint_auth_method": "none",
        "redirect_uris": ["http://127.0.0.1:8765/callback"],
    }, as_json=True)
    if st >= 300:
        sys.exit(f"registro falló {st}: {txt[:300]}")
    reg = json.loads(txt)
    _save(CLIENT_FILE, reg)
    return reg["client_id"]


def login():
    cid = client_id()
    st, _, txt = _post(f"{AUTH}/device_authorization",
                       {"client_id": cid, "scope": "openid email offline_access", "resource": MCP_URL})
    if st >= 300:
        sys.exit(f"device_authorization falló {st}: {txt[:300]}")
    d = json.loads(txt)
    print("ABRÍ:", d.get("verification_uri_complete") or d["verification_uri"])
    print("CÓDIGO:", d["user_code"], "· vence en", d.get("expires_in"), "s", flush=True)
    interval = d.get("interval", 5)
    fin = time.time() + d.get("expires_in", 600)
    while time.time() < fin:
        time.sleep(interval)
        st, _, txt = _post(f"{AUTH}/token", {"grant_type": DEVICE_GRANT, "device_code": d["device_code"],
                                             "client_id": cid})
        r = json.loads(txt or "{}")
        if st == 200:
            r["obtenido"] = time.time()
            _save(TOKEN_FILE, r)
            print("login: OK", "(con refresh)" if r.get("refresh_token") else "(SIN refresh_token)")
            return
        err = r.get("error")
        if err == "slow_down":
            interval += 5
        elif err != "authorization_pending":
            sys.exit(f"login falló: {txt[:300]}")
    sys.exit("login: venció el código")


def access_token():
    if not TOKEN_FILE.exists():
        sys.exit("sin token: correr `granola_mcp.py login`")
    t = json.loads(TOKEN_FILE.read_text())
    if time.time() < t["obtenido"] + t.get("expires_in", 3600) - 120:
        return t["access_token"]
    if not t.get("refresh_token"):
        sys.exit("token vencido y sin refresh: correr `granola_mcp.py login`")
    st, _, txt = _post(f"{AUTH}/token", {"grant_type": "refresh_token", "refresh_token": t["refresh_token"],
                                         "client_id": client_id()})
    if st != 200:
        sys.exit(f"refresh falló {st}: {txt[:300]}")
    n = json.loads(txt)
    n.setdefault("refresh_token", t["refresh_token"])
    n["obtenido"] = time.time()
    _save(TOKEN_FILE, n)
    return n["access_token"]


def _rpc(payload, tok, sid=None):
    h = {"Authorization": f"Bearer {tok}", "Accept": "application/json, text/event-stream"}
    if sid:
        h["Mcp-Session-Id"] = sid
    st, hdr, txt = _post(MCP_URL, payload, headers=h, as_json=True)
    if st >= 300:
        raise RuntimeError(f"MCP {st}: {txt[:300]}")
    sid = sid or hdr.get("Mcp-Session-Id") or hdr.get("mcp-session-id")
    if "event-stream" in (hdr.get("Content-Type") or hdr.get("content-type") or ""):
        datos = [l[5:].strip() for l in txt.splitlines() if l.startswith("data:")]
        txt = datos[-1] if datos else ""
    return sid, (json.loads(txt) if txt.strip() else None)


def call(tool, args):
    tok = access_token()
    sid, _ = _rpc({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
        "protocolVersion": "2025-06-18", "capabilities": {},
        "clientInfo": {"name": "granola-watch", "version": "0.1"}}}, tok)
    _rpc({"jsonrpc": "2.0", "method": "notifications/initialized"}, tok, sid)
    _, r = _rpc({"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                 "params": {"name": tool, "arguments": args}}, tok, sid)
    if "error" in r:
        raise RuntimeError(f"tool {tool}: {r['error']}")
    return "\n".join(c.get("text", "") for c in r["result"].get("content", []) if c.get("type") == "text")


if __name__ == "__main__":
    if sys.argv[1:2] == ["login"]:
        login()
    elif sys.argv[1:2] == ["call"]:
        print(call(sys.argv[2], json.loads(sys.argv[3] if len(sys.argv) > 3 else "{}")))
    else:
        sys.exit(__doc__)
