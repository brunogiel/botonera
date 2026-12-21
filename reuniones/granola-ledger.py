#!/usr/bin/env python3
"""Ledger de reuniones de Granola: que se proceso, adonde fue, que queda pendiente.

Donde vive (todo configurable):
  ledger  ~/.config/granola-watch/ledger.jsonl   (o la variable GRANOLA_LEDGER)
  rutas   ~/.config/granola-watch/rutas.json     (o la variable GRANOLA_RUTAS; modelo: rutas.ejemplo.json)
  GRANOLA_WATCH_CONF cambia la carpeta de config entera (sirve para probar sin tocar lo real).

Una linea JSON por meeting_id. Append-only: una entrada nueva del mismo id
gana sobre la anterior, pero la vieja no se borra (queda la historia).

Uso:
  granola-ledger.py check <id> [<id>...]        estado de esos ids. Exit 1 si falta alguno
  granola-ledger.py ruta --id <id>              destino canonico de esa reunion
  granola-ledger.py add --id ID --fecha F ...   registra una reunion

El titulo nunca va en la linea de comandos: lo controla quien organiza la reunion y puede traer
comillas o $(...). `ruta` y `add` lo leen solos de transcripts/<id>.titulo.txt (lo deja el detector),
o de la ruta que digas con --titulo-archivo. Los ids se validan: solo letras, numeros, _ y -.
  granola-ledger.py list [--estado E] [--desde F] [--destino D] [--json]
  granola-ledger.py pendientes [--desde F] [--numerar]   lo que falta procesar
  granola-ledger.py marcar 1 4 7-12 --estado procesada   cierra por numero de esa lista
  granola-ledger.py por-ubicar                  lo destilado que espera un lugar canonico
  granola-ledger.py diff                        stdin: [{"id","titulo","fecha"}] -> lo no registrado, ya ruteado
  granola-ledger.py stats                       conteo por estado
"""
import argparse, json, os, re, sys, unicodedata
from datetime import datetime

CONF = os.environ.get("GRANOLA_WATCH_CONF") or os.path.expanduser("~/.config/granola-watch")
LEDGER = os.environ.get("GRANOLA_LEDGER") or os.path.join(CONF, "ledger.jsonl")
RUTAS = os.environ.get("GRANOLA_RUTAS") or os.path.join(CONF, "rutas.json")

ID_RE = re.compile(r"^[A-Za-z0-9_-]+$")
TERMINALES = {"procesada", "derivada", "fuera-de-perimetro", "sin-contenido", "por-ubicar"}
ESTADOS = TERMINALES | {"pendiente"}


def norm(s):
    """Minusculas y sin acentos, para que 'Reunión' matchee 'reunion'."""
    s = (s or "").lower()
    return "".join(c for c in unicodedata.normalize("NFD", s)
                   if unicodedata.category(c) != "Mn")


def id_valido(s):
    """El id arma rutas de archivo: solo caracteres seguros."""
    if not ID_RE.match(s or ""):
        raise argparse.ArgumentTypeError(f"id invalido {s!r} (solo letras, numeros, _ y -)")
    return s


def titulo_de(a):
    """Titulo de la reunion sin pasarlo por el shell.

    Orden: --titulo (uso programatico, sin shell) > --titulo-archivo > transcripts/<id>.titulo.txt.
    Devuelve None si no hay ninguno.
    """
    if getattr(a, "titulo", None):
        return a.titulo
    ruta = getattr(a, "titulo_archivo", None)
    if not ruta and getattr(a, "id", None):
        ruta = os.path.join(CONF, "transcripts", f"{a.id}.titulo.txt")
    if ruta and os.path.isfile(ruta):
        with open(ruta, encoding="utf-8") as f:
            return " ".join(f.read().split()) or None
    return None


def sin_titulo(a):
    donde = getattr(a, "titulo_archivo", None) or os.path.join(CONF, "transcripts", f"{a.id}.titulo.txt")
    print(f"error: no encuentro el titulo de {a.id} en {donde}. Lo deja el detector. "
          "A mano: guardalo con tu herramienta de escritura de archivos (no con echo) y repeti, "
          "o pasa --titulo-archivo <ruta>.", file=sys.stderr)
    return 1


def cargar_rutas():
    try:
        with open(RUTAS, encoding="utf-8") as f:
            return json.load(f)
    except OSError:
        sys.exit(f"error: no puedo leer {RUTAS}. Copia rutas.ejemplo.json ahi y editalo (o corre instalar.sh).")
    except json.JSONDecodeError as ex:
        sys.exit(f"error: {RUTAS} no es JSON valido ({ex})")


def es_privada(titulo, cfg):
    t = norm(titulo)
    return any(norm(p) in t for p in cfg["_privados"]["patrones"])


def rutear(titulo, cfg):
    """titulo -> (estado, destino, skill). El primer patron que matchea gana.

    Nada queda sin destino: lo que no matchea cae en por ubicar (_default), se destila
    igual y espera ahi a que le des un lugar propio.
    """
    if es_privada(titulo, cfg):
        return "fuera-de-perimetro", None, None
    t = norm(titulo)
    for r in cfg["rutas"]:
        if norm(r["patron"]) in t:
            return "pendiente", r["destino"], r.get("skill", "procesar-reunion")
    dflt = cfg["_default"]
    return "pendiente", dflt["destino"], dflt["skill"]


def leer():
    """Ultimo estado por id, respetando el orden de escritura."""
    if not os.path.exists(LEDGER):
        return {}
    out = {}
    with open(LEDGER, encoding="utf-8") as f:
        for n, linea in enumerate(f, 1):
            linea = linea.strip()
            if not linea or linea.startswith("//"):
                continue
            try:
                e = json.loads(linea)
            except json.JSONDecodeError:
                print(f"aviso: linea {n} ilegible, salteada", file=sys.stderr)
                continue
            if e.get("meeting_id"):
                out[e["meeting_id"]] = e
    return out


def escribir(entrada):
    os.makedirs(os.path.dirname(LEDGER), mode=0o700, exist_ok=True)
    fd = os.open(LEDGER, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    with os.fdopen(fd, "a", encoding="utf-8") as f:
        f.write(json.dumps(entrada, ensure_ascii=False) + "\n")


def fila(e):
    est = e.get("estado", "?")
    tit = e.get("titulo") or "(sin titulo: fuera de perimetro)"
    dst = e.get("destino") or "-"
    return f"{e.get('fecha','?'):<12} {est:<19} {tit[:46]:<46} {dst}"


def cmd_check(a):
    led = leer()
    falta = False
    for i in a.ids:
        e = led.get(i)
        if e:
            print(f"YA  {i}  {e.get('estado')}  {e.get('titulo') or '(privada)'}")
        else:
            print(f"NO  {i}  sin registrar")
            falta = True
    return 1 if falta else 0


def cmd_ruta(a):
    cfg = cargar_rutas()
    titulo = titulo_de(a)
    if not titulo:
        return sin_titulo(a)
    estado, destino, skill = rutear(titulo, cfg)
    # categoria: el id de categorias.json de la botonera (opcional, para el home); carpeta: destino absoluto
    cat = next((r.get("categoria") for r in cfg["rutas"] if norm(r["patron"]) in norm(titulo)), None) \
        if estado != "fuera-de-perimetro" else None
    raiz = os.path.expanduser(cfg.get("_raiz") or "")
    carpeta = os.path.join(raiz, destino) if destino else None
    privada = estado == "fuera-de-perimetro"
    print(json.dumps({"titulo": None if privada else titulo, "estado": estado, "destino": destino,
                      "carpeta": carpeta, "skill": skill, "categoria": cat}, ensure_ascii=False))
    # exit 2 = cayo en por ubicar, no matcheo ningun patron
    return 2 if destino == cfg["_default"]["destino"] else 0


def cmd_add(a):
    cfg = cargar_rutas()
    if a.estado and a.estado not in ESTADOS:
        print(f"error: estado invalido. Validos: {sorted(ESTADOS)}", file=sys.stderr)
        return 1
    titulo = titulo_de(a)
    if not titulo and not a.estado:
        return sin_titulo(a)
    estado, destino, skill = rutear(titulo or "", cfg)
    # La privacidad la decide el titulo, no solo el estado que llega: una privada nunca guarda titulo.
    privada = es_privada(titulo or "", cfg) or a.estado == "fuera-de-perimetro"
    if privada:
        if a.estado and a.estado != "fuera-de-perimetro":
            print("aviso: el titulo matchea un patron privado: se registra fuera-de-perimetro, sin titulo",
                  file=sys.stderr)
        estado = "fuera-de-perimetro"
    else:
        estado = a.estado or estado
    if estado == "por-ubicar" and not a.artefacto:
        print("error: por-ubicar exige --artefacto (la nota y el transcript ya escritos). "
              "Si no se destilo, la reunion sigue sin registrar.", file=sys.stderr)
        return 1
    entrada = {
        "meeting_id": a.id,
        "fecha": a.fecha,
        "titulo": None if privada else titulo,
        "estado": estado,
        "destino": None if privada else (a.destino or destino),
        "skill": a.skill or skill,
        "artefactos": [] if privada else (a.artefacto or []),
        "registrado": a.registrado or datetime.now().strftime("%Y-%m-%d"),
    }
    if a.nota and not privada:
        entrada["nota"] = a.nota
    escribir(entrada)
    print(json.dumps(entrada, ensure_ascii=False))
    return 0


def _filtrar(a):
    ent = list(leer().values())
    if getattr(a, "estado", None):
        ent = [e for e in ent if e.get("estado") == a.estado]
    if getattr(a, "desde", None):
        ent = [e for e in ent if (e.get("fecha") or "") >= a.desde]
    if getattr(a, "destino", None):
        ent = [e for e in ent if a.destino in (e.get("destino") or "")]
    return sorted(ent, key=lambda e: e.get("fecha") or "")


def cmd_list(a):
    ent = _filtrar(a)
    if a.json:
        print(json.dumps(ent, ensure_ascii=False, indent=2))
    else:
        for e in ent:
            print(fila(e))
        print(f"\n{len(ent)} reunion(es)")
    return 0


def cmd_pendientes(a):
    ent = [e for e in _filtrar(a) if e.get("estado") not in TERMINALES]
    for n, e in enumerate(ent, 1):
        print(f"{n:>3}  {fila(e)}" if a.numerar else fila(e))
    print(f"\n{len(ent)} sin procesar")
    if a.numerar:
        print("Cerrar las que ya hiciste:  granola-ledger.py marcar <n> [<n>...] --estado procesada")
    return 0


def cmd_por_ubicar(a):
    """Lo que vive en la carpeta por ubicar (_default) esperando un lugar propio.

    Sirve para revisar de a poco: si tres notas apuntan al mismo lugar, es hora de
    sumar una ruta nueva en rutas.json.
    """
    cfg = cargar_rutas()
    q = cfg["_default"]["destino"]
    ent = [e for e in leer().values()
           if e.get("estado") == "por-ubicar" or (e.get("destino") == q)]
    ent.sort(key=lambda e: e.get("fecha") or "")
    for e in ent:
        marca = "destilada" if e.get("estado") == "por-ubicar" else "sin destilar"
        print(f"{fila(e)}  [{marca}]")
    print(f"\n{len(ent)} en por ubicar. Si varias comparten tema, suma una ruta en rutas.json.")
    return 0


def cmd_diff(a):
    """stdin: [{"id","titulo","fecha"}] -> las que NO estan en el ledger, ya ruteadas."""
    cfg = cargar_rutas()
    led = leer()
    try:
        entrada = json.load(sys.stdin)
    except json.JSONDecodeError as ex:
        print(f"error: stdin no es JSON valido ({ex})", file=sys.stderr)
        return 1
    nuevas = []
    for m in entrada:
        mid = m.get("id") or m.get("meeting_id")
        if not mid or mid in led:
            continue
        estado, destino, skill = rutear(m.get("titulo", ""), cfg)
        privada = estado == "fuera-de-perimetro"
        nuevas.append({
            "meeting_id": mid,
            "fecha": m.get("fecha"),
            "titulo": None if privada else m.get("titulo"),
            "estado": estado, "destino": destino, "skill": skill,
        })
    print(json.dumps(nuevas, ensure_ascii=False, indent=2))
    return 0


def cmd_marcar(a):
    """Cierra pendientes por su numero en `pendientes --numerar`.

    Existe para cerrar en bloque lo que ya procesaste a mano, sin tipear uuids:
      granola-ledger.py pendientes --numerar
      granola-ledger.py marcar 1 4 7-12 --estado procesada --nota "ya la habia hecho"
    """
    ent = [e for e in sorted(leer().values(), key=lambda e: e.get("fecha") or "")
           if e.get("estado") not in TERMINALES]
    nums = set()
    for tok in a.numeros:
        if "-" in tok:
            i, j = tok.split("-", 1)
            nums.update(range(int(i), int(j) + 1))
        else:
            nums.add(int(tok))
    malos = [n for n in nums if not 1 <= n <= len(ent)]
    if malos:
        print(f"error: fuera de rango (hay {len(ent)} pendientes): {sorted(malos)}", file=sys.stderr)
        return 1
    if a.estado not in ESTADOS:
        print(f"error: estado invalido. Validos: {sorted(ESTADOS)}", file=sys.stderr)
        return 1
    for n in sorted(nums):
        e = dict(ent[n - 1])
        e["estado"] = a.estado
        e["registrado"] = datetime.now().strftime("%Y-%m-%d")
        if a.destino: e["destino"] = a.destino
        if a.nota: e["nota"] = a.nota
        escribir(e)
        print(f'{n:>3}  {e["fecha"]}  {(e.get("titulo") or "(privada)")[:44]:<44} -> {a.estado}')
    print(f"\n{len(nums)} marcada(s) como {a.estado}")
    return 0


def cmd_stats(a):
    ent = list(leer().values())
    c = {}
    for e in ent:
        c[e.get("estado", "?")] = c.get(e.get("estado", "?"), 0) + 1
    for k in sorted(c, key=lambda k: -c[k]):
        print(f"{c[k]:>4}  {k}")
    print(f"{len(ent):>4}  TOTAL")
    return 0


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("check"); s.add_argument("ids", nargs="+", type=id_valido); s.set_defaults(f=cmd_check)
    s = sub.add_parser("ruta")
    s.add_argument("--id", type=id_valido, required=True)
    s.add_argument("--titulo-archivo", help="archivo con el titulo (default: transcripts/<id>.titulo.txt)")
    s.set_defaults(f=cmd_ruta)

    s = sub.add_parser("add")
    s.add_argument("--id", required=True, type=id_valido); s.add_argument("--fecha", required=True)
    s.add_argument("--titulo", help=argparse.SUPPRESS)   # uso programatico (el detector, sin shell)
    s.add_argument("--titulo-archivo", help="archivo con el titulo (default: transcripts/<id>.titulo.txt)")
    s.add_argument("--estado"); s.add_argument("--destino")
    s.add_argument("--skill"); s.add_argument("--artefacto", action="append")
    s.add_argument("--nota"); s.add_argument("--registrado")
    s.set_defaults(f=cmd_add)

    s = sub.add_parser("list")
    s.add_argument("--estado"); s.add_argument("--desde"); s.add_argument("--destino")
    s.add_argument("--json", action="store_true"); s.set_defaults(f=cmd_list)

    s = sub.add_parser("pendientes"); s.add_argument("--desde")
    s.add_argument("--numerar", action="store_true"); s.set_defaults(f=cmd_pendientes)

    s = sub.add_parser("marcar"); s.add_argument("numeros", nargs="+")
    s.add_argument("--estado", default="procesada"); s.add_argument("--destino")
    s.add_argument("--nota"); s.set_defaults(f=cmd_marcar)
    s = sub.add_parser("por-ubicar"); s.set_defaults(f=cmd_por_ubicar)
    s = sub.add_parser("diff"); s.set_defaults(f=cmd_diff)
    s = sub.add_parser("stats"); s.set_defaults(f=cmd_stats)

    a = p.parse_args()
    sys.exit(a.f(a))


if __name__ == "__main__":
    main()
