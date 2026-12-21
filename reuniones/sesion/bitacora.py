#!/usr/bin/env python3
"""Bitácora de la sesión «Reuniones». Una línea JSON por evento.

Uso:
  bitacora.py anotar <meeting_id> --titulo T --proyecto P --clave K --estado E [--hilos "a,b"] [--paso N] [--nota X]
  bitacora.py hoy | buscar <texto> | abiertas
Override de ruta: env BITACORA_PATH. GRANOLA_WATCH_CONF cambia la carpeta de config entera.
"""
import argparse, json, os, re, sys, unicodedata
from datetime import datetime

# solo-fyi: tanda publicada sin cards de tarea ni decisión, solo el fyi con los
# pendientes de la nota + la card de cierre. Es una espera abierta, igual que publicada.
# sin-accionables queda por compatibilidad: hoy siempre hay tanda.
ESTADOS = ["recibida", "extraida", "publicada", "solo-fyi", "aplicada", "sin-accionables", "derivada", "error"]
CERRADOS = {"aplicada", "sin-accionables", "derivada"}
ESPERANDO = {"publicada", "solo-fyi"}


ID_RE = re.compile(r"^[A-Za-z0-9_-]+$")


def conf():
    return os.environ.get("GRANOLA_WATCH_CONF") or os.path.expanduser("~/.config/granola-watch")


def ruta():
    return os.environ.get("BITACORA_PATH") or os.path.join(conf(), "bitacora.jsonl")


def norm(s):
    s = unicodedata.normalize("NFD", str(s or "").lower())
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def leer():
    p = ruta()
    out = []
    if not os.path.exists(p):
        return out
    with open(p, encoding="utf-8") as f:
        for ln in f:
            ln = ln.strip()
            if not ln:
                continue
            try:
                out.append(json.loads(ln))
            except ValueError:
                continue
    return out


def ultimos(evs):
    """Último estado por meeting_id; hereda campos vacíos de eventos previos."""
    res = {}
    for e in evs:
        mid = e.get("meeting_id")
        if not mid:
            continue
        base = dict(res.get(mid, {}))
        base.update({k: v for k, v in e.items() if v not in (None, "", [])})
        res[mid] = base
    return res


def linea(e):
    hilos = ",".join(e.get("hilos") or [])
    partes = [e.get("ts", "")[:16].replace("T", " "), f"[{e.get('estado','?')}]",
              e.get("titulo", "?"), f"· {e.get('proyecto','?')}", f"· clave={e.get('clave','-')}"]
    if hilos:
        partes.append(f"· hilos={hilos}")
    if e.get("paso") is not None:
        partes.append(f"· paso={e['paso']}")
    if e.get("nota"):
        partes.append(f"· {e['nota']}")
    partes.append(f"· id={e.get('meeting_id')}")
    return " ".join(partes)


def cmd_anotar(a):
    if a.estado not in ESTADOS:
        sys.exit(f"estado inválido: {a.estado} (válidos: {', '.join(ESTADOS)})")
    if not ID_RE.match(a.meeting_id or ""):
        sys.exit(f"meeting_id inválido: {a.meeting_id!r} (solo letras, números, _ y -)")
    if not a.titulo:
        tf = os.path.join(conf(), "transcripts", f"{a.meeting_id}.titulo.txt")
        if os.path.exists(tf):
            a.titulo = open(tf, encoding="utf-8").read().strip()
    ev = {"ts": datetime.now().astimezone().isoformat(timespec="seconds"), "meeting_id": a.meeting_id,
          "titulo": a.titulo, "proyecto": a.proyecto, "clave": a.clave, "estado": a.estado,
          "hilos": [h.strip() for h in a.hilos.split(",") if h.strip()] if a.hilos else [],
          "paso": a.paso, "nota": a.nota}
    ev = {k: v for k, v in ev.items() if v not in (None, "")}
    p = ruta()
    os.makedirs(os.path.dirname(p), mode=0o700, exist_ok=True)
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    with os.fdopen(fd, "a", encoding="utf-8") as f:
        f.write(json.dumps(ev, ensure_ascii=False) + "\n")
    print("ok:", linea(ev))


def cmd_hoy(_):
    hoy = datetime.now().astimezone().date().isoformat()
    filas = [e for e in ultimos(leer()).values()
             if e.get("ts", "")[:10] == hoy or e.get("estado") not in CERRADOS]
    filas.sort(key=lambda e: e.get("ts", ""))
    if not filas:
        print("Bitácora: sin reuniones de hoy ni abiertas.")
        return
    print(f"Bitácora de reuniones ({len(filas)}):")
    for e in filas:
        print("-", linea(e))


def cmd_buscar(a):
    q = norm(a.texto)
    filas = [e for e in ultimos(leer()).values() if q in norm(e.get("titulo")) or q in norm(e.get("proyecto"))]
    filas.sort(key=lambda e: e.get("ts", ""))
    if not filas:
        print("Sin coincidencias.")
    for e in filas:
        print("-", linea(e))


def cmd_abiertas(_):
    claves = sorted({e.get("clave") for e in ultimos(leer()).values()
                     if e.get("estado") in ESPERANDO and e.get("clave")})
    if not claves:
        print("Esperas abiertas: ninguna.")
        return
    print("Esperas abiertas (relanzar esperar.py para cada clave):")
    for c in claves:
        print("-", c)


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    s = sp.add_parser("anotar")
    s.add_argument("meeting_id")
    # Solo --estado es obligatorio. Sin --titulo se toma del archivo que deja el detector
    # (transcripts/<id>.titulo.txt): el título nunca tiene que pasar por el shell.
    s.add_argument("--estado", required=True)
    for k in ("titulo", "proyecto", "clave"):
        s.add_argument(f"--{k}")
    s.add_argument("--hilos")
    s.add_argument("--paso", type=int)
    s.add_argument("--nota")
    s.set_defaults(f=cmd_anotar)
    sp.add_parser("hoy").set_defaults(f=cmd_hoy)
    b = sp.add_parser("buscar")
    b.add_argument("texto")
    b.set_defaults(f=cmd_buscar)
    sp.add_parser("abiertas").set_defaults(f=cmd_abiertas)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
