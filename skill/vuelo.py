#!/usr/bin/env python3
"""Vuelo: cada sesión anota qué hace y su próximo paso; la pestaña Sesiones lo muestra en el grupo «En vuelo».

Uso:
  python3 vuelo.py anotar "<qué hace>" "<próximo paso>" [--titulo T] [--estado trabajando|esperando] [--seco]
  python3 vuelo.py cerrar [--seco]
  python3 vuelo.py hook                      # para los hooks de Claude Code (lee el evento por stdin)

`anotar` hace upsert de la fila de esta sesión (`bm_vuelo_anotar`): al arrancar y cada vez que cambia el rumbo. Una sesión que
queda esperando una respuesta del usuario usa `--estado esperando`. `cerrar` la saca de En vuelo (`bm_vuelo_cerrar`): al terminar.
Una fila que nadie toca en 48 h deja de mostrarse sola.

`hook` marca sola la fila como frenada cuando la sesión termina un turno (evento Stop) y la vuelve a «trabajando» cuando sigue
(UserPromptSubmit o PostToolUse). Solo toca filas que esta máquina anotó (las recuerda en ~/.config/botonera/vuelo/); una que
el agente puso en «esperando» a mano no se toca.

El session_id sale como en armar.py: CLAUDE_CODE_HOST_SESSION_ID o, si no, BM_SESSION_ID. Sin session_id avisa por stderr y sale 0
sin escribir nada (una sesión sin id no tiene fila que anotar). Lo mismo sin config de la botonera. El título por defecto sale de la
título de la conversación en la app de Claude
(si no se puede leer, de la carpeta y el branch de git donde corre); `--titulo` lo pisa. Cada campo se recorta a 140 caracteres con «…».
`--seco` imprime lo que mandaría (sin el secret) y no llama a la red.

Sale 0 siempre que no sea un error de uso: anotar el vuelo nunca tiene que trabar el laburo de la sesión.
"""
import argparse
import glob
import json
import os
import re
import subprocess
import sys

import maestro

MAX = 140
ESTADOS = ("trabajando", "esperando")


def id_sesion():
    """Igual que armar.id_sesion: el de la sesión de Claude Code o, si no hay, BM_SESSION_ID. Sin ninguno, None.
    (No se importa armar.py: es un script grande que no tiene que cargarse para anotar una línea.)"""
    return (os.environ.get("CLAUDE_CODE_HOST_SESSION_ID") or os.environ.get("BM_SESSION_ID") or "").strip() or None


def recortar(texto, tope=MAX):
    """Una sola línea, sin espacios de más; si pasa el tope, corta y cierra con «…» (el total queda en `tope`)."""
    t = " ".join(str(texto if texto is not None else "").split())
    return t if len(t) <= tope else t[:tope - 1].rstrip() + "…"


# donde la app de Claude guarda sus datos: macOS, Linux y Windows
DIRS_APP = ("~/Library/Application Support/Claude", "~/.config/Claude", "~/AppData/Roaming/Claude")


def titulo_app(sid):
    """El título con que la app de Claude muestra esta conversación, o None (otro agente, sin app o sin título)."""
    if not re.fullmatch(r"local_[A-Za-z0-9_-]+", sid or ""):
        return None
    for base in DIRS_APP:
        patron = os.path.join(glob.escape(os.path.expanduser(base)), "claude-code-sessions", "*", "*", sid + ".json")
        for ruta in glob.glob(patron):
            try:
                with open(ruta, encoding="utf-8") as f:
                    titulo = json.load(f).get("title")
            except (OSError, ValueError, AttributeError):
                continue
            if isinstance(titulo, str) and titulo.strip():
                return titulo.strip()
    return None


def titulo_por_defecto(cwd=None):
    """«carpeta · branch» del lugar donde corre (el branch se omite en main/master/HEAD o fuera de git)."""
    cwd = cwd or os.getcwd()
    carpeta = os.path.basename(os.path.normpath(cwd)) or cwd
    try:
        rama = subprocess.run(["git", "-C", cwd, "rev-parse", "--abbrev-ref", "HEAD"], capture_output=True, text=True,
                              timeout=5).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        rama = ""
    if rama and rama not in ("main", "master", "HEAD") and rama.split("/")[-1] != carpeta:
        return f"{carpeta} · {rama}"
    return carpeta


def ruta_fila(sid):
    nombre = re.sub(r"[^A-Za-z0-9_-]", "_", sid)
    return os.path.join(os.path.expanduser("~/.config/botonera/vuelo"), nombre + ".json")


def leer_fila(sid):
    try:
        with open(ruta_fila(sid), encoding="utf-8") as f:
            fila = json.load(f)
        return fila if isinstance(fila, dict) and isinstance(fila.get("body"), dict) else None
    except (OSError, ValueError):
        return None


def guardar_fila(sid, body, auto=False):
    """Lo último anotado, para que el hook pueda cambiarle el estado. Si no se puede escribir, el hook no hace nada."""
    ruta = ruta_fila(sid)
    try:
        os.makedirs(os.path.dirname(ruta), exist_ok=True)
        with open(ruta, "w", encoding="utf-8") as f:
            json.dump({"body": body, "auto": auto}, f, ensure_ascii=False)
    except OSError:
        pass


def borrar_fila(sid):
    try:
        os.remove(ruta_fila(sid))
    except OSError:
        pass


def hook(sid, evento):
    """Stop frena una fila «trabajando»; cualquier señal de que la sesión sigue devuelve la que frenó el hook."""
    fila = leer_fila(sid)
    if not fila:
        return 0
    body, auto = fila["body"], bool(fila.get("auto"))
    if evento == "Stop" and body.get("p_estado") == "trabajando":
        nuevo, auto = "esperando", True
    elif evento in ("UserPromptSubmit", "PostToolUse") and auto:
        nuevo, auto = "trabajando", False
    else:
        return 0
    cfg = maestro.config()
    if not cfg:
        return 0
    body = {**body, "p_estado": nuevo}
    try:
        maestro.rpc("bm_vuelo_anotar", {"p_secret": cfg["BM_SECRET"], **body})
    except maestro.ErrorMaestro as ex:
        print(f"vuelo: no llegó a la base ({ex})", file=sys.stderr)
        return 0
    guardar_fila(sid, body, auto)
    return 0


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="vuelo.py", description="Anota o cierra la fila «En vuelo» de esta sesión.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("anotar", help="qué hace y próximo paso")
    a.add_argument("que_hace")
    a.add_argument("proximo")
    a.add_argument("--titulo")
    a.add_argument("--estado", choices=ESTADOS, default="trabajando")
    a.add_argument("--seco", action="store_true")
    c = sub.add_parser("cerrar", help="saca esta sesión de En vuelo")
    c.add_argument("--seco", action="store_true")
    sub.add_parser("hook", help="lo llaman los hooks de Claude Code")
    args = ap.parse_args(argv)

    sid = id_sesion()
    if args.cmd == "hook":   # corre en cada turno: callado, y sin nada que hacer no toca la red
        try:
            evento = json.load(sys.stdin).get("hook_event_name")
        except (ValueError, AttributeError):
            return 0
        return hook(sid, evento) if sid else 0
    if not sid:
        print("vuelo: sin session_id (ni CLAUDE_CODE_HOST_SESSION_ID ni BM_SESSION_ID): no anoté nada", file=sys.stderr)
        return 0

    if args.cmd == "anotar":
        nombre = "bm_vuelo_anotar"
        body = {"p_session_id": sid,
                "p_titulo": recortar(args.titulo or titulo_app(sid) or titulo_por_defecto()),
                "p_que_hace": recortar(args.que_hace),
                "p_proximo": recortar(args.proximo),
                "p_estado": args.estado}
    else:
        nombre = "bm_vuelo_cerrar"
        body = {"p_session_id": sid}

    if args.seco:
        print(f"vuelo (seco): {nombre} " + json.dumps(body, ensure_ascii=False))
        return 0
    cfg = maestro.config()
    if not cfg:
        print("vuelo: sin config (~/.config/botonera/env): no anoté nada", file=sys.stderr)
        return 0
    try:
        maestro.rpc(nombre, {"p_secret": cfg["BM_SECRET"], **body})
    except maestro.ErrorMaestro as ex:
        print(f"vuelo: no llegó a la base ({ex})", file=sys.stderr)
        return 0
    if args.cmd == "anotar":
        guardar_fila(sid, body)
    else:
        borrar_fila(sid)
    print(f"vuelo: {'anotado' if args.cmd == 'anotar' else 'cerrado'} · {sid}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
