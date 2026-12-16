#!/usr/bin/env python3
"""granola-watch: detector de reuniones nuevas de Granola. SIN modelo, sin `claude -p`.

Dos piezas:
  - launchd com.botonera.granola-cola corre `--encolar` cada 2 min, con o sin la app abierta: detecta, baja el
    transcript y deja la reunión en ~/.config/granola-watch/cola/<id>.json. Si una espera más de 3 min y no
    hay escucha viva, avisa (obstáculo en la botonera + notificación de la Mac), una vez por reunión.
  - la conversación «Reuniones» corre `--escuchar` en background: toma de la cola la más vieja y SALE
    imprimiendo UNA línea:

    granola: REUNION <meeting_id> <ruta del transcript> «<título>»

La conversación que escucha procesa la reunión (skill procesar-reunion, modo sesión) y relanza el detector.

Detección (misma lógica de siempre):
  1) search_meetings de los últimos 2 días (granola_mcp.py, ya autenticado).
  2) Las que no están en state.json: privadas -> se registran en el ledger SIN título y se cierran
     (nunca se baja su transcript; el filtro corre ANTES de bajar nada); el resto -> `granola-ledger.py diff`
     (si ya están procesadas se descartan) y quedan "esperando transcript".
  3) Una reunión está LISTA cuando: el transcript existe, mide lo mismo que en la corrida anterior
     (total_chars estable) y su meeting_at fue hace más de 10 min. transcript_pending -> espera;
     no_transcript / transcript_deleted -> se registra sin-contenido SOLO si pasaron 10 min desde la última
     actividad (max de meeting_at, updated_at, ends_at) y el veredicto se repite en dos vueltas con el mismo
     updated_at; antes de eso puede seguir grabando y espera. 6 h sin transcript -> se suelta.
  4) De las listas sale UNA sola por vez, la más vieja. Se baja a ~/.config/granola-watch/transcripts/<id>.txt
     (chmod 600, fuera de tus carpetas sincronizadas), se la marca vista en state.json (no se vuelve a emitir) y se imprime la línea.

Primera corrida = SIEMBRA: marca como vistas las reuniones que ya existen y no emite ninguna.

Modos:
  --encolar           UNA pasada de detección (la del launchd): baja TODAS las listas a la cola, revisa las
                      sin-contenido de las últimas 24 h (cada 10 min) y avisa si alguna espera sin escucha.
  --escuchar          mira la cola cada 30 s; si hay una, la emite y sale 0. Si el launchd no pasó en 5 min,
                      detecta ella misma cada 2 min (mismo código, mismo watch.lock). Candado :
                      un segundo --escuchar con otro vivo imprime «granola: ya hay otra escucha viva» y sale 0.
                      Latido en ~/.config/granola-watch/latido.json en cada vuelta.
  --escuchar --dry-run  UNA pasada: imprime la línea REUNION que emitiría (o «granola: nada listo»). No escribe
                      state ni ledger, no baja nada, no toma el candado. Lee el state real, solo lectura.
  --titulo-prueba T   (con --dry-run) chequea si el título T sería fuera-de-perimetro. No guarda ni loguea T.
  --una-vez           UNA pasada --encolar y emite la más vieja de la cola. Para pruebas a mano.
  (sin flag / --once) lo que llamaría launchd si se lo reinstalara: UNA pasada que solo OBSERVA. Actualiza
                      state.json (pendientes, estabilidad) y loguea lo que emitiría, pero no baja, no marca
                      ni imprime REUNION. Así un launchd reinstalado por rollback no le roba reuniones a la sesión.
  --dry-run           sin --escuchar: pasada de observación con su propio state-dry.json.

Salida: 0 siempre que la falla sea de red; 1 si es de lógica o de login. Solo stdlib + granola_mcp.
"""
import argparse
import fcntl
import html
import json
import os
import re
import subprocess
import sys
import time
import traceback
import urllib.error
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import granola_mcp  # noqa: E402

# ---------------- Config ----------------
HOME = os.path.expanduser("~")
# GRANOLA_WATCH_CONF solo para pruebas en seco: apunta todo el estado a una carpeta descartable.
CONF = Path(os.environ.get("GRANOLA_WATCH_CONF") or (Path(HOME) / ".config" / "granola-watch"))
COLA = CONF / "cola"                 # <id>.json: reuniones listas, transcript bajado, esperando a la sesión
ENTREGADAS = COLA / "entregadas"     # las que la escucha ya le pasó a la conversación
PASADA_FILE = CONF / "pasada.json"   # última pasada de detección (launchd o escucha)
STATE_FILE = CONF / "state.json"
STATE_DRY = CONF / "state-dry.json"
LOCK_FILE = CONF / "watch.lock"
LOG_FILE = CONF / "watch.log"
TRANSCRIPTS = CONF / "transcripts"
EXTRACCION = CONF / "extraccion"     # <id>.json: lo que deja el extractor (lo escribe el agente, 600)
LATIDO_FILE = CONF / "latido.json"
PID_FILE = CONF / "escucha.pid"

AQUI = Path(__file__).resolve().parent
# Dónde está el ledger: junto al script (así lo instala instalar.sh), o en la carpeta del skill, o donde diga la variable.
LEDGER_PY = Path(os.environ.get("GRANOLA_LEDGER_PY") or next(
    (p for p in (AQUI / "granola-ledger.py",
                 Path(HOME) / ".claude" / "skills" / "procesar-reunion" / "granola-ledger.py") if p.exists()),
    AQUI / "granola-ledger.py"))
# Los patrones de reuniones privadas viven en rutas.json (el mismo archivo que usa el ledger).
RUTAS_JSON = Path(os.environ.get("GRANOLA_RUTAS") or (CONF / "rutas.json"))

MAX_INTENTOS = 2                     # descargas fallidas antes de soltarla y avisar en el log
INTERVALO = 120                      # segundos entre pasadas de detección
TICK_ESCUCHA = 30                    # la escucha mira la cola cada 30 s
PASADA_FRESCA = timedelta(minutes=5) # si el launchd pasó hace menos, la escucha no detecta por su cuenta
AVISO_ESPERA = timedelta(minutes=3)  # reunión en cola sin escucha viva -> aviso (botonera + notificación de la Mac)
REVISAR_CADA = timedelta(minutes=10) # una sin-contenido se vuelve a mirar cada 10 min...
REVISAR_POR = timedelta(hours=24)    # ...durante 24 h (a veces el transcript llega tarde)
# obstaculo.py de la botonera, para el aviso «la escucha no está». Si no está, el aviso sale solo como notificación de la Mac.
BOTONERA_DIR = Path(os.environ.get("GRANOLA_BOTONERA_DIR") or (Path(HOME) / ".claude" / "skills" / "botonera"))
OBSTACULO_PY = BOTONERA_DIR / "obstaculo.py"
CMD_ESCUCHAR = f'python3 "{Path(__file__).resolve()}" --escuchar'

VENTANA_DIAS = 2                     # qué mira cada corrida
VENTANA_SIEMBRA_DIAS = 7             # qué marca como vista la primera vez
MIN_ANTIGUEDAD = timedelta(minutes=10)
MAX_ESPERA = timedelta(hours=6)
LOG_MAX_BYTES = 1_000_000
RETENCION_DIAS = 14                  # transcripts, extracciones y entregadas viven 14 días
ID_RE = re.compile(r"^[A-Za-z0-9_-]+$")   # el id arma rutas de archivo: solo caracteres seguros

FINALES = ("no_transcript", "transcript_deleted")
ESPERAR = ("transcript_pending", "not_happened_yet")

DRY = False


# ---------------- Utilidades ----------------
def log(msg):
    linea = f"[{datetime.now().isoformat(timespec='seconds')}]{' [dry]' if DRY else ''} {msg}"
    print(linea, flush=True)
    try:
        CONF.mkdir(parents=True, exist_ok=True, mode=0o700)
        if LOG_FILE.exists() and LOG_FILE.stat().st_size > LOG_MAX_BYTES:
            os.replace(LOG_FILE, str(LOG_FILE) + ".1")   # rotación simple: una generación
            os.chmod(str(LOG_FILE) + ".1", 0o600)
        fd = os.open(LOG_FILE, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        with os.fdopen(fd, "a") as f:
            f.write(linea + "\n")
    except OSError:
        pass


def ahora():
    return datetime.now(timezone.utc)


def parse_dt(s):
    """ISO con offset -> datetime aware. Tolera 'Z' y cualquier largo de fracción (python 3.9)."""
    m = re.match(r"^(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.(\d+))?(Z|[+-]\d\d:\d\d)?$", (s or "").strip())
    if not m:
        raise ValueError(f"fecha ilegible: {s!r}")
    base, frac, tz = m.groups()
    tz = "+00:00" if tz in (None, "Z") else tz
    return datetime.fromisoformat(f"{base}.{(frac or '0')[:6].ljust(6, '0')}{tz}")


def norm(s):
    import unicodedata
    s = (s or "").lower()
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def cargar_state(path):
    try:
        st = json.loads(path.read_text())
    except (OSError, ValueError):
        st = {}
    st.setdefault("seeded", False)
    st.setdefault("seen", {})
    st.setdefault("pending", {})
    st.setdefault("revisar", {})     # sin-contenido que se vuelven a mirar por si el transcript llega tarde
    return st


def guardar_state(path, st):
    CONF.mkdir(parents=True, exist_ok=True, mode=0o700)
    corte = (ahora() - timedelta(days=30)).isoformat()
    st["seen"] = {k: v for k, v in st["seen"].items() if v >= corte}
    tmp = str(path) + ".tmp"
    with open(tmp, "w") as f:
        json.dump(st, f, indent=1, ensure_ascii=False)
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)


# ---------------- Privacidad ----------------
def patrones_privados():
    """Los patrones de _privados salen de rutas.json. Si el archivo no existe, no se lee o sigue siendo
    el de ejemplo, no se procesa nada: sin saber qué es privado no se abre nada.
    Devuelve (patrones, motivo): patrones es None si hay que frenar, y motivo dice por qué."""
    try:
        cfg = json.loads(RUTAS_JSON.read_text(encoding="utf-8"))
        patrones = cfg["_privados"]["patrones"]
    except (OSError, ValueError, KeyError):
        return None, (f"no puedo leer {RUTAS_JSON}. Copiá rutas.ejemplo.json ahí y editalo. "
                      "Sin saber qué es privado no abro nada.")
    if cfg.get("_ejemplo"):
        return None, (f"{RUTAS_JSON} sigue siendo el de ejemplo (tiene \"_ejemplo\": true). Editá la lista "
                      "_privados.patrones y las rutas, y sacá esa línea. Sin eso no abro nada.")
    return patrones, ""


def es_privada(titulo, patrones):
    t = norm(titulo)
    return any(norm(p) in t for p in patrones)


# ---------------- Ledger ----------------
def ledger(*args, stdin=None):
    """Corre granola-ledger.py. Devuelve (exit, stdout). Lanza OSError si el script no se puede leer."""
    if not os.access(LEDGER_PY, os.R_OK):
        raise OSError(f"no puedo leer {LEDGER_PY}")
    r = subprocess.run([sys.executable, str(LEDGER_PY), *args], input=stdin,
                       capture_output=True, text=True, timeout=60)
    return r.returncode, r.stdout


def ledger_diff(reuniones):
    """Las que NO están en el ledger. Si el ledger no se lee, devuelve todas (el Paso 0 de la sesión lo cubre)."""
    try:
        rc, out = ledger("diff", stdin=json.dumps(reuniones))
        if rc == 0:
            return {m["meeting_id"] for m in json.loads(out)}
        log(f"ledger diff salió {rc}; sigo sin filtrar")
    except (OSError, ValueError, subprocess.TimeoutExpired) as e:
        log(f"ledger no disponible ({e}); sigo sin filtrar, el Paso 0 de la sesión lo cubre")
    return {m["id"] for m in reuniones}


def ledger_check(mid):
    try:
        rc, _ = ledger("check", mid)
        return rc == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def ledger_estado(mid):
    """Último estado de mid en el ledger ('procesada', 'sin-contenido'…) o None si no está o no se lee."""
    try:
        rc, out = ledger("check", mid)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if rc != 0:
        return None
    partes = out.split()
    return partes[2] if len(partes) >= 3 and partes[0] == "YA" else None


def ledger_add(mid, fecha, estado, titulo=None, nota=None):
    """Registra. Para privadas NO se pasa título (el ledger igual lo anula)."""
    if DRY:
        log(f"ledger add {mid} {fecha} {estado} (no se escribe)")
        return
    args = ["add", "--id", mid, "--fecha", fecha, "--estado", estado]
    if titulo and estado != "fuera-de-perimetro":
        args += ["--titulo", titulo]
    if nota:
        args += ["--nota", nota]
    try:
        rc, _ = ledger(*args)
        if rc != 0:
            log(f"ledger add {mid} salió {rc}")
    except (OSError, subprocess.TimeoutExpired) as e:
        log(f"ledger add {mid} falló ({e}); queda solo en state.json")


def cerrar_privada(st, mid, p):
    """Una pendiente cuyo título (refrescado) ahora matchea un patrón privado: se cierra sin título,
    se borra lo que haya quedado en disco y no se baja nada."""
    log(f"privada {mid}: el título actual matchea un patrón privado, se cierra sin título")   # nunca el título
    ledger_add(mid, (p.get("meeting_at") or "")[:10], "fuera-de-perimetro")
    if not DRY:
        for ext in (".txt", ".titulo.txt"):
            try:
                (TRANSCRIPTS / f"{mid}{ext}").unlink()
            except OSError:
                pass
    st["pending"].pop(mid, None)
    st["seen"][mid] = ahora().isoformat()


# ---------------- Granola ----------------
ATTR_RE = re.compile(r'(\w+)="(.*?)"(?=\s+\w+="|\s*/?>)', re.S)


def buscar_reuniones(desde, limite=100):
    """search_meetings -> [{id, titulo, meeting_at}]. Pagina si el MCP dice has_more."""
    out, cursor = [], None
    for _ in range(5):
        args = {"from_date": desde, "limit": limite, "max_participants": 2}
        if cursor:
            args["cursor"] = cursor
        txt = granola_mcp.call("search_meetings", args)
        for m in re.finditer(r"<meeting\s+(.*?)>", txt, re.S):
            a = {k: html.unescape(v.replace('\\"', '"')) for k, v in ATTR_RE.findall(m.group(1))}
            if a.get("id") and not ID_RE.match(a["id"]):
                log("reunión con id inválido descartada (no se registra su título)")
                continue
            if a.get("id"):
                out.append({"id": a["id"], "titulo": a.get("title", ""),
                            "meeting_at": a.get("meeting_at") or a.get("date", ""),
                            # updated_at avanza mientras Granola graba; ends_at = fin del evento de calendario.
                            "updated_at": a.get("updated_at") or a.get("created_at") or "",
                            "ends_at": a.get("ends_at", "")})
        pag = re.search(r"<pagination\s+(.*?)/?>", txt, re.S)
        pa = dict(ATTR_RE.findall(pag.group(1))) if pag else {}
        cursor = pa.get("next_cursor")
        if pa.get("has_more") != "true" or not cursor:
            break
    return out


def transcript(mid, offset=0, max_chars=1000):
    txt = granola_mcp.call("get_meeting_transcript", {"meeting_id": mid, "max_chars": max_chars, "offset": offset})
    if "{" not in txt:
        # Texto plano sin JSON (ej. reunión que no pasó todavía). Se trata como no disponible: espera,
        # y el tope de 6 h la suelta.
        return {"transcript": None, "transcript_unavailable": txt[:300]}
    return json.loads(txt[txt.index("{"):])


def motivo_no_disponible(r):
    """('espera'|'final'|None, motivo). None = hay transcript."""
    if r.get("transcript"):
        return None, ""
    u = r.get("transcript_unavailable")
    blob = json.dumps(u if u is not None else r, ensure_ascii=False)
    for f in FINALES:
        if f in blob:
            return "final", f
    for e in ESPERAR:
        if e in blob:
            return "espera", e
    return "espera", "sin_motivo"   # transcript vacío sin motivo reconocible: esperar, el tope de 6 h lo suelta


def bajar_transcript(mid, destino):
    """Costura por offset hasta que truncated sea falso. Devuelve el largo."""
    partes, offset, total = [], 0, None
    for _ in range(40):
        r = transcript(mid, offset=offset, max_chars=80000)
        total = r.get("total_chars", total)
        partes.append(r.get("transcript") or "")
        if not r.get("truncated"):
            break
        nuevo = r.get("next_offset")
        if not nuevo or nuevo <= offset:
            raise RuntimeError("next_offset no avanza")
        offset = nuevo
    else:
        raise RuntimeError("transcript demasiado largo (40 tramos)")
    texto = "".join(partes)
    if total and len(texto) < total * 0.95:
        raise RuntimeError(f"transcript incompleto: {len(texto)} de {total}")
    destino.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(destino, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(texto)
    os.chmod(destino, 0o600)
    return len(texto)


# ---------------- La corrida ----------------
def sembrar(st):
    desde = (datetime.now() - timedelta(days=VENTANA_SIEMBRA_DIAS)).strftime("%Y-%m-%d")
    reus = buscar_reuniones(desde)
    ts = ahora().isoformat()
    for m in reus:
        st["seen"][m["id"]] = ts
    st["seeded"] = True
    log(f"SIEMBRA: {len(reus)} reuniones existentes marcadas como vistas. No se procesa ninguna.")


def clasificar_nuevas(st, patrones):
    desde = (datetime.now() - timedelta(days=VENTANA_DIAS)).strftime("%Y-%m-%d")
    # Los evt_ son reuniones futuras del calendario: no tienen transcript y, al grabarse, Granola les da
    # un id nuevo. Se ignoran sin marcarlas como vistas.
    reus = [m for m in buscar_reuniones(desde) if not m["id"].startswith("evt_")]
    # Las pendientes refrescan updated_at / ends_at en cada vuelta: es lo que dice si sigue grabando.
    for m in reus:
        p = st["pending"].get(m["id"])
        if p is not None:
            for k in ("updated_at", "ends_at"):
                if m.get(k):
                    p[k] = m[k]
            if m.get("titulo"):
                p["titulo"] = m["titulo"]      # el título puede cambiar: el filtro de privadas se repite
    nuevas = [m for m in reus if m["id"] not in st["seen"] and m["id"] not in st["pending"]]
    log(f"search: {len(reus)} en la ventana, {len(nuevas)} sin ver")
    ts = ahora().isoformat()
    candidatas = []
    for m in nuevas:
        fecha = m["meeting_at"][:10]
        if es_privada(m["titulo"], patrones):
            log(f"privada {m['id']} {fecha}: se registra sin título y se cierra")   # nunca el título
            ledger_add(m["id"], fecha, "fuera-de-perimetro")
            st["seen"][m["id"]] = ts
        else:
            candidatas.append(m)
    if candidatas:
        faltan = ledger_diff([{"id": m["id"], "titulo": m["titulo"], "fecha": m["meeting_at"][:10]}
                              for m in candidatas])
        for m in candidatas:
            if m["id"] not in faltan:
                log(f"ya en el ledger: {m['id']} «{m['titulo']}», se ignora")
                st["seen"][m["id"]] = ts
            else:
                st["pending"][m["id"]] = {"titulo": m["titulo"], "meeting_at": m["meeting_at"],
                                          "updated_at": m.get("updated_at", ""), "ends_at": m.get("ends_at", ""),
                                          "first_seen": ts, "last_total": None, "intentos": 0}
                log(f"nueva, esperando transcript: {m['id']} «{m['titulo']}» ({m['meeting_at']})")


def ultima_actividad(p, meeting_at):
    """Lo más reciente entre meeting_at, updated_at y el fin del evento de calendario (si lo hay)."""
    candidatos = [meeting_at]
    for k in ("updated_at", "ends_at"):
        try:
            candidatos.append(parse_dt(p.get(k) or ""))
        except ValueError:
            pass
    return max(candidatos)


def revisar_sin_contenido(st):
    """Las sin-contenido de las últimas 24 h se vuelven a mirar cada 10 min. Si Granola ya tiene transcript,
    vuelven a pendientes (reabierta) y siguen el camino normal: estable dos vueltas, se baja, se encola.
    A veces Granola tarda en publicar el transcript: sin esta revisión, esa reunión quedaría perdida."""
    ts, now = ahora().isoformat(), ahora()
    for mid, r in list(st["revisar"].items()):
        try:
            desde, ultima = parse_dt(r["desde"]), parse_dt(r["ultima"])
        except (KeyError, ValueError):
            st["revisar"].pop(mid)
            continue
        if now - desde > REVISAR_POR:
            log(f"{mid} «{r['titulo']}»: 24 h sin transcript, queda sin-contenido")
            st["revisar"].pop(mid)
            continue
        if now - ultima < REVISAR_CADA:
            continue
        r["ultima"] = ts
        tipo, motivo = motivo_no_disponible(transcript(mid))
        if tipo is not None:
            log(f"{mid} «{r['titulo']}»: sigue sin transcript ({motivo}), la miro de nuevo en 10 min")
            continue
        log(f"{mid} «{r['titulo']}»: REABIERTA, el transcript llegó tarde; vuelve a pendientes")
        st["revisar"].pop(mid)
        st["seen"].pop(mid, None)
        st["pending"][mid] = {"titulo": r["titulo"], "meeting_at": r["meeting_at"], "updated_at": "",
                              "ends_at": "", "first_seen": ts, "last_total": None, "intentos": 0,
                              "reabierta": True, "revisar_desde": r["desde"]}


def evaluar_pendientes(st, patrones):
    """Devuelve las listas, ordenadas de la más vieja a la más nueva."""
    listas, ts = [], ahora().isoformat()
    for mid in [m for m in st["pending"] if m.startswith("evt_")]:
        log(f"{mid}: reunión futura del calendario, sale de pendientes")
        st["pending"].pop(mid)
    for mid, p in list(st["pending"].items()):
        if es_privada(p.get("titulo", ""), patrones):
            cerrar_privada(st, mid, p)
            continue
        fecha = p["meeting_at"][:10]
        try:
            meeting_at = parse_dt(p["meeting_at"])
        except ValueError:
            meeting_at = parse_dt(p["first_seen"])
        espera_desde = max(meeting_at, parse_dt(p["first_seen"]))
        r = transcript(mid)
        tipo, motivo = motivo_no_disponible(r)
        if tipo == "final":
            # Un no_transcript no es final mientras la reunión puede seguir grabando (si se mira
            # al minuto de empezar, se descartaría una charla que recién arranca). Misma vara que LISTA: 10 min de
            # quietud (MIN_ANTIGUEDAD) desde la última actividad, y el mismo veredicto en dos vueltas
            # seguidas sin que updated_at se mueva.
            actividad = ultima_actividad(p, meeting_at)
            quieta = ahora() - actividad >= MIN_ANTIGUEDAD
            confirmada = p.get("final_visto") is not None and p["final_visto"] == p.get("updated_at", "")
            if not (quieta and confirmada):
                p["final_visto"] = p.get("updated_at", "") if quieta else None
                razon = ("actividad hace menos de 10 min" if not quieta
                         else "falta confirmarlo en la próxima vuelta")
                log(f"{mid} «{p['titulo']}»: {motivo} pero puede seguir grabando ({razon}), espero")
                continue
            log(f"{mid} «{p['titulo']}»: {motivo}, sin transcript posible -> sin-contenido "
                f"(la vuelvo a mirar cada 10 min por 24 h)")
            ledger_add(mid, fecha, "sin-contenido", titulo=p["titulo"], nota=f"granola-watch: {motivo}")
            st["pending"].pop(mid)
            st["seen"][mid] = ts
            st["revisar"][mid] = {"titulo": p["titulo"], "meeting_at": p["meeting_at"],
                                  "desde": p.get("revisar_desde") or ts, "ultima": ts}
            continue
        if tipo == "espera":
            if ahora() - espera_desde > MAX_ESPERA:
                log(f"{mid} «{p['titulo']}»: 6 h sin transcript ({motivo}), la suelto sin registrar")
                st["pending"].pop(mid)
                st["seen"][mid] = ts
            else:
                log(f"{mid} «{p['titulo']}»: transcript no disponible ({motivo}), espero")
            continue
        total = r.get("total_chars") or 0
        estable = p["last_total"] is not None and total == p["last_total"] and total > 0
        p["last_total"] = total
        if ahora() - meeting_at < MIN_ANTIGUEDAD:
            log(f"{mid} «{p['titulo']}»: {total} chars, pero la reunión es de hace menos de 10 min, espero")
        elif not estable:
            log(f"{mid} «{p['titulo']}»: {total} chars, todavía no estable (necesito el mismo largo dos corridas seguidas)")
        else:
            log(f"{mid} «{p['titulo']}»: LISTA ({total} chars estables)")
            listas.append((meeting_at, mid))
    return [mid for _, mid in sorted(listas)]


def procesar(st, mid, modo, patrones):
    """Devuelve (mid, ruta, título) si hay que emitir la reunión, o None.
    modo: 'emitir' (baja, marca, devuelve) · 'dry' (solo devuelve, no baja ni marca) · 'observar' (solo loguea)."""
    p = st["pending"][mid]
    if es_privada(p.get("titulo", ""), patrones):   # último control antes de bajar nada
        cerrar_privada(st, mid, p)
        return None
    if p.get("reabierta") and ledger_estado(mid) == "sin-contenido":
        log(f"{mid} «{p['titulo']}»: el ledger dice sin-contenido, pero ahora hay transcript; sigue")
    elif ledger_check(mid):
        # Otra sesión la procesó mientras esperaba el transcript. No se baja ni se emite nada.
        log(f"ya en el ledger: {mid} «{p['titulo']}», la procesó otra sesión, se cierra")
        if modo != "dry":
            st["pending"].pop(mid)
            st["seen"][mid] = ahora().isoformat()
        return None
    ruta = TRANSCRIPTS / f"{mid}.txt"
    if modo == "observar":
        log(f"emitiría REUNION {mid} «{p['titulo']}» (modo observar: no se baja ni se marca)")
        return None
    if modo == "dry":
        log(f"bajaría el transcript completo de {mid} a {ruta} y emitiría REUNION")
        return (mid, ruta, p["titulo"])
    try:
        n = bajar_transcript(mid, ruta)
    except (RuntimeError, OSError) as e:
        if "MCP 4" in str(e):
            raise
        p["intentos"] += 1
        log(f"descarga fallida {mid} «{p['titulo']}» ({e}); intento {p['intentos']}/{MAX_INTENTOS}")
        if p["intentos"] >= MAX_INTENTOS:
            log(f"ABANDONADA {mid} «{p['titulo']}» tras {p['intentos']} intentos. Queda sin registrar: pedile a tu agente que la procese a mano")
            st["pending"].pop(mid)
            st["seen"][mid] = ahora().isoformat()
        return None
    log(f"transcript bajado: {n} chars -> {ruta}")
    st["pending"].pop(mid)                       # lo mismo que marcaba "lanzada": no se vuelve a emitir
    st["seen"][mid] = ahora().isoformat()
    return (mid, ruta, p["titulo"])


def limpiar_transcripts():
    """Transcripts, títulos, extracciones y entregadas: 14 días."""
    corte = time.time() - RETENCION_DIAS * 86400
    for carpeta, patron in ((TRANSCRIPTS, "*.txt"), (EXTRACCION, "*.json"), (ENTREGADAS, "*.json")):
        for f in carpeta.glob(patron):
            try:
                if f.stat().st_mtime < corte:
                    f.unlink()
            except OSError:
                pass


def correr(modo):
    """Una pasada de detección. Devuelve (rc, emision). emision = (mid, ruta, título) o None.
    modo: 'emitir' | 'dry' (solo lectura del state real) | 'observar' | 'observar-dry' (state-dry.json)."""
    patrones, motivo = patrones_privados()
    if patrones is None:
        log(f"ERROR: {motivo}")
        return 1, None
    solo_lectura = modo == "dry"
    st_path = STATE_DRY if modo == "observar-dry" else STATE_FILE
    st = cargar_state(st_path)
    emision = None
    try:
        if not st["seeded"]:
            if solo_lectura:
                log("el state real no está sembrado; en dry-run no siembro")
                return 0, None
            sembrar(st)
            return 0, None
        clasificar_nuevas(st, patrones)
        if not solo_lectura:
            revisar_sin_contenido(st)
        listas = evaluar_pendientes(st, patrones)
        if modo == "encolar":
            # Todas las listas bajan y entran a la cola; la sesión igual las toma de a una .
            for mid in listas:
                meeting_at = st["pending"].get(mid, {}).get("meeting_at", "")
                em = procesar(st, mid, "emitir", patrones)
                if em:
                    encolar(em, meeting_at)
            if not listas:
                log("nada listo")
        elif listas:
            if len(listas) > 1:
                log(f"{len(listas)} listas; sale una sola (la más vieja), las otras esperan la próxima corrida")
            emision = procesar(st, listas[0], {"emitir": "emitir", "dry": "dry"}.get(modo, "observar"), patrones)
        else:
            log("nada listo")
    finally:
        if not solo_lectura:
            guardar_state(st_path, st)
    if not solo_lectura:
        limpiar_transcripts()
        if modo == "encolar":
            marcar_pasada()
            avisar_si_nadie_escucha()
    return 0, emision


# ---------------- Cola (launchd encola, la conversación consume) ----------------
def encolar(emision, meeting_at):
    mid, ruta, titulo = emision
    COLA.mkdir(parents=True, exist_ok=True, mode=0o700)
    dato = {"meeting_id": mid, "ruta": str(ruta), "titulo": titulo, "meeting_at": meeting_at,
            "encolada": ahora().isoformat()}
    tmp = COLA / f".{mid}.json.tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(json.dumps(dato, ensure_ascii=False))
    os.replace(tmp, COLA / f"{mid}.json")
    log(f"EN COLA {mid} «{titulo}»")


def leer_cola():
    """Entradas de la cola, de la reunión más vieja a la más nueva."""
    out = []
    for f in COLA.glob("*.json"):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
            d["_archivo"] = f
            out.append(d)
        except (OSError, ValueError):
            continue
    return sorted(out, key=lambda d: (d.get("meeting_at") or d.get("encolada") or ""))


def tomar_de_cola():
    """Saca la más vieja de la cola (la mueve a entregadas/) y devuelve (mid, ruta, título), o None.
    Si el transcript ya no está (limpieza de 14 días), la descarta con un log."""
    for d in leer_cola():
        ENTREGADAS.mkdir(parents=True, exist_ok=True, mode=0o700)
        destino = ENTREGADAS / d["_archivo"].name
        try:
            os.replace(d["_archivo"], destino)       # atómico: dos escuchas nunca toman la misma
        except OSError:
            continue
        if not Path(d["ruta"]).exists():
            log(f"cola: {d['meeting_id']} sin transcript en disco, se descarta")
            continue
        return d["meeting_id"], d["ruta"], d.get("titulo", "")
    return None


def marcar_pasada():
    try:
        tmp = str(PASADA_FILE) + ".tmp"
        with open(tmp, "w") as f:
            json.dump({"ts": ahora().isoformat(), "pid": os.getpid()}, f)
        os.replace(tmp, PASADA_FILE)
    except OSError:
        pass


def pasada_reciente():
    try:
        return ahora() - parse_dt(json.loads(PASADA_FILE.read_text())["ts"]) < PASADA_FRESCA
    except (OSError, ValueError, KeyError):
        return False


def escucha_viva():
    """True si una escucha (--escuchar) tiene tomado el candado de escucha.pid."""
    try:
        f = open(PID_FILE, "a+")
    except OSError:
        return False
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        f.close()
        return True
    fcntl.flock(f, fcntl.LOCK_UN)
    f.close()
    return False


def escucha_vieja():
    """True si la escucha viva es de antes de la cola (su latido no dice "cola"): esa no lee la cola y
    detecta por su cuenta. Con ella viva, el launchd solo observa, para no dejarle reuniones en una cola
    que nadie mira. Se resuelve sola la próxima vez que la conversación relanza el detector."""
    if not escucha_viva():
        return False
    try:
        lat = json.loads(LATIDO_FILE.read_text())
        pid = int(PID_FILE.read_text().strip() or 0)
    except (OSError, ValueError):
        return True
    return not (lat.get("cola") and lat.get("pid") == pid)


def avisar(titulo, minutos):
    """Aviso de reunión esperando: obstáculo en la botonera (Te esperan a vos) + notificación de la Mac.
    El título viaja como argumento, nunca dentro de un string de shell o AppleScript."""
    corto = titulo if len(titulo) <= 60 else titulo[:57] + "…"
    seco = DRY or os.environ.get("GRANOLA_WATCH_AVISO_SECO") == "1"
    if OBSTACULO_PY.exists():
        args = [sys.executable, str(OBSTACULO_PY),
                "--titulo", f"Abrir la conversación Reuniones: «{corto}» espera",
                "--comando", CMD_ESCUCHAR,
                "--frena", f"la tanda de la reunión «{corto}»",
                "--por-que", "la conversación Reuniones no está escuchando",
                "--retoma", "Al relanzar el detector, la conversación toma la cola sola, de la más vieja a la más nueva.",
                "--de", "reuniones"]
        if seco:
            args.append("--seco")
        try:
            r = subprocess.run(args, capture_output=True, text=True, timeout=320)
            log(f"aviso botonera{' (seco)' if seco else ''}: exit {r.returncode}")
        except (OSError, subprocess.TimeoutExpired) as e:
            log(f"aviso botonera falló ({e})")
    else:
        log(f"aviso botonera: no encuentro {OBSTACULO_PY} (GRANOLA_BOTONERA_DIR); va solo la notificación")
    msg = f"«{corto}» espera hace {minutos} min y nadie la procesa"
    if seco:
        log(f"notificación Mac (seco): {msg}")
        return
    try:
        subprocess.run(["osascript", "-e", "on run argv", "-e",
                        'display notification (item 1 of argv) with title "Reuniones" sound name "Glass"',
                        "-e", "end run", msg], capture_output=True, timeout=15)
    except (OSError, subprocess.TimeoutExpired) as e:
        log(f"notificación Mac falló ({e})")


def avisar_si_nadie_escucha():
    """Una vez por reunión: si espera en la cola más de 3 min y no hay escucha viva, avisa."""
    if escucha_viva():
        return
    for d in leer_cola():
        # La marca de «ya avisé» va en un archivo aparte: reescribir la entrada podría resucitarla si la
        # escucha la tomó en el medio.
        marca = COLA / f".avisada-{d['meeting_id']}"
        if marca.exists():
            continue
        try:
            espera = ahora() - parse_dt(d["encolada"])
        except (KeyError, ValueError):
            continue
        if espera < AVISO_ESPERA:
            continue
        minutos = int(espera.total_seconds() // 60)
        log(f"AVISO {d['meeting_id']} «{d.get('titulo','')}»: {minutos} min en cola sin escucha")
        avisar(d.get("titulo", ""), minutos)
        try:
            fd = os.open(marca, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w") as f:
                f.write(ahora().isoformat())
        except OSError:
            pass
    # Limpieza: marcas de reuniones que ya salieron de la cola.
    en_cola = {d["meeting_id"] for d in leer_cola()}
    for m in COLA.glob(".avisada-*"):
        if m.name[len(".avisada-"):] not in en_cola:
            try:
                m.unlink()
            except OSError:
                pass


def emitir_linea(emision):
    mid, ruta, titulo = emision
    titulo = " ".join(str(titulo).split())
    try:  # el título viaja por archivo a bitacora.py y al ledger, nunca por el shell
        tf = Path(str(ruta)).with_suffix(".titulo.txt")
        fd = os.open(tf, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(titulo)
    except Exception:
        pass
    print(f"granola: REUNION {mid} {ruta} «{titulo}»", flush=True)


# ---------------- Candado y latido ----------------
def tomar_candado():
    """Candado de una sola escucha: pidfile + flock (el flock se suelta solo si el proceso muere, así que un
    pid viejo nunca bloquea). Además se chequea el pid escrito con kill(pid, 0). Devuelve el file object o None."""
    CONF.mkdir(parents=True, exist_ok=True, mode=0o700)
    f = open(PID_FILE, "a+")
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        f.seek(0)
        try:
            pid = int((f.read() or "0").strip() or 0)
            os.kill(pid, 0)          # vivo
        except (ValueError, ProcessLookupError):
            pass                      # pid muerto con flock tomado: raro; el flock manda, hay otra escucha
        except PermissionError:
            pass
        f.close()
        return None
    f.seek(0)
    f.truncate()
    f.write(str(os.getpid()))
    f.flush()
    return f


def latir():
    """Latido local: dice que la escucha está viva (lo lee escucha_vieja y el hook). Nunca mata el loop."""
    try:
        CONF.mkdir(parents=True, exist_ok=True)
        tmp = str(LATIDO_FILE) + ".tmp"
        with open(tmp, "w") as f:
            # "cola": 1 dice que esta escucha consume la cola.
            json.dump({"ts": datetime.now().astimezone().isoformat(timespec="seconds"), "pid": os.getpid(),
                       "cola": 1}, f)
        os.replace(tmp, LATIDO_FILE)
    except Exception:
        pass


def pasada_con_lock_de_estado(modo):
    """Una pasada protegida por watch.lock (que no se pise con otra pasada). Devuelve (rc, emision) o None si ocupado."""
    lock = open(LOCK_FILE, "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        lock.close()
        return None
    try:
        return correr(modo)
    finally:
        lock.close()


def manejar(modo):
    """Corre una pasada traduciendo errores a (rc, emision). rc None = error de red, seguir."""
    try:
        r = pasada_con_lock_de_estado(modo)
        if r is None:
            log("otra pasada sigue activa, salto esta vuelta")
            return 0, None
        return r
    except (urllib.error.URLError, TimeoutError, ConnectionError, subprocess.TimeoutExpired) as e:
        log(f"red: {e!r}; reintenta la próxima vuelta")
        return 0, None
    except RuntimeError as e:
        if "MCP 4" in str(e):
            log(f"ERROR de auth/consulta con Granola: {e}")
            return 1, None
        log(f"red/MCP: {e}; reintenta la próxima vuelta")
        return 0, None
    except SystemExit as e:
        log(f"ERROR de login de Granola: {e}. Correr `python3 granola_mcp.py login`.")
        return 1, None
    except Exception:
        log("ERROR de lógica:\n" + traceback.format_exc())
        return 1, None


def escuchar():
    candado = tomar_candado()
    if candado is None:
        print("granola: ya hay otra escucha viva", flush=True)
        return 0
    log(f"escucha iniciada, pid {os.getpid()}")
    # La detección la hace el launchd (--encolar). La escucha consume la cola cada 30 s. Si el launchd no
    # pasó en los últimos 5 min (apagado, rollback), la escucha detecta por su cuenta cada 2 min: mismo
    # código, mismo watch.lock, así nunca se pisan.
    errores, ultimo_latido, ultima_deteccion = 0, 0.0, 0.0
    while True:
        if time.time() - ultimo_latido >= INTERVALO:
            latir()
            ultimo_latido = time.time()
        emision = tomar_de_cola()
        if emision is None and not pasada_reciente() and time.time() - ultima_deteccion >= INTERVALO:
            ultima_deteccion = time.time()
            rc, _ = manejar("encolar")
            if rc == 1:
                errores += 1
                if errores >= 3:   # login roto o bug: no girar en falso para siempre
                    print("granola: escucha caída (3 errores seguidos), ver watch.log", flush=True)
                    return 1
            else:
                errores = 0
            emision = tomar_de_cola()
        if emision:
            log(f"cola -> sesión: {emision[0]} «{emision[2]}»")
            emitir_linea(emision)
            return 0
        time.sleep(TICK_ESCUCHA)


def probar_candado():
    """Solo para tests: toma el candado y duerme, sin detectar nada."""
    candado = tomar_candado()
    if candado is None:
        print("granola: ya hay otra escucha viva", flush=True)
        return 0
    while True:
        latir()
        time.sleep(INTERVALO)


def main():
    global DRY
    ap = argparse.ArgumentParser(description="Detector de Granola: emite una línea REUNION cuando hay una lista")
    ap.add_argument("--escuchar", action="store_true", help="mira la cola cada 30 s; sale con la línea REUNION")
    ap.add_argument("--encolar", action="store_true",
                    help="una pasada de detección que baja las listas a la cola y avisa si nadie escucha (launchd)")
    ap.add_argument("--una-vez", action="store_true", help="una pasada real: baja, marca y emite")
    ap.add_argument("--dry-run", action="store_true", help="no escribe state/ledger, no baja nada")
    ap.add_argument("--titulo-prueba", help="con --dry-run: chequea el filtro de privados sobre este título")
    ap.add_argument("--once", action="store_true", help="alias del modo observar (lo que llamaba launchd)")
    ap.add_argument("--probar-candado", action="store_true", help=argparse.SUPPRESS)
    args = ap.parse_args()
    DRY = args.dry_run

    for d in (CONF, TRANSCRIPTS, COLA, ENTREGADAS, EXTRACCION):
        d.mkdir(parents=True, exist_ok=True, mode=0o700)
        os.chmod(d, 0o700)

    if args.titulo_prueba is not None:
        if not args.dry_run:
            print("granola: --titulo-prueba solo con --dry-run")
            return 1
        patrones, motivo = patrones_privados()
        if patrones is None:
            print(f"granola: {motivo}")
            return 1
        print("granola: título de prueba fuera-de-perimetro (no se baja ni se guarda)" if es_privada(args.titulo_prueba, patrones)
              else "granola: título de prueba NO es privado (seguiría el flujo normal)")
        return 0
    if args.probar_candado:
        return probar_candado()
    if args.escuchar and args.dry_run:
        for d in leer_cola():
            print(f"granola: en cola {d['meeting_id']} (encolada {d.get('encolada','?')}); la escucha la tomaría primero", flush=True)
        print(f"granola: escucha viva={escucha_viva()} · pasada del launchd reciente={pasada_reciente()}", flush=True)
        rc, emision = manejar("dry")
        if emision:
            emitir_linea(emision)
        else:
            print("granola: nada listo", flush=True)
        return rc
    if args.escuchar:
        return escuchar()
    if args.encolar:
        if escucha_vieja():
            log("escucha viva con código anterior a la cola: el launchd solo observa esta vuelta")
            rc, _ = manejar("observar")
            return rc
        rc, _ = manejar("encolar")
        return rc
    if args.una_vez:
        rc, _ = manejar("encolar")
        emision = tomar_de_cola()
        if emision:
            emitir_linea(emision)
        else:
            print("granola: nada listo", flush=True)
        return rc
    rc, _ = manejar("observar-dry" if args.dry_run else "observar")
    return rc


if __name__ == "__main__":
    sys.exit(main())
