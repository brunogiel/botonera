#!/usr/bin/env python3
"""SessionStart (compact|resume): reinyecta sesion.md + bitácora SOLO en la conversación «Reuniones».
Contrato: JSON por stdin; salida JSON hookSpecificOutput.additionalContext. Nunca falla fuerte."""
import json, os, subprocess, sys, traceback
from datetime import datetime

AQUI = os.path.dirname(os.path.abspath(__file__))


def conf():
    """Misma carpeta de config que el detector (GRANOLA_WATCH_CONF cambia la de siempre)."""
    return os.environ.get("GRANOLA_WATCH_CONF") or os.path.expanduser("~/.config/granola-watch")


def log(msg):
    try:
        p = os.path.join(conf(), "hook.log")
        os.makedirs(os.path.dirname(p), mode=0o700, exist_ok=True)
        fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        with os.fdopen(fd, "a", encoding="utf-8") as f:
            f.write(f"{datetime.now().isoformat(timespec='seconds')} {msg}\n")
    except Exception:
        pass


def escucha_activa(tp):
    """True si algún tool_use Bash del assistant corre granola_watch.py --escuchar sin --dry-run."""
    with open(tp, encoding="utf-8", errors="replace") as f:
        for ln in f:
            try:
                e = json.loads(ln)
            except ValueError:
                continue
            msg = e.get("message") if isinstance(e, dict) else None
            if not isinstance(msg, dict) or msg.get("role") != "assistant":
                continue
            cont = msg.get("content")
            if not isinstance(cont, list):
                continue
            for b in cont:
                if isinstance(b, dict) and b.get("type") == "tool_use" and b.get("name") == "Bash":
                    inp = b.get("input") or {}
                    c = (inp.get("command") or "").strip()
                    # Solo cuenta lanzar el detector de verdad: python3 como comando, en background, sin dry-run.
                    # Un grep/cat/sed que nombre el texto no dispara.
                    if (inp.get("run_in_background") and c.startswith("python3")
                            and "granola_watch.py" in c and "--escuchar" in c and "--dry-run" not in c):
                        return True
    return False


def estado_detector():
    """Una línea: si la escucha (--escuchar) está viva y cuántas reuniones esperan en la cola."""
    import fcntl, glob
    carpeta = conf()
    viva = False
    try:
        with open(os.path.join(carpeta, "escucha.pid"), "a+") as f:
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                fcntl.flock(f, fcntl.LOCK_UN)
            except OSError:
                viva = True
    except OSError:
        pass
    n = len(glob.glob(os.path.join(carpeta, "cola", "*.json")))
    if viva:
        return f"[Detector: escucha VIVA · {n} reunión(es) en cola]"
    return (f"⚠ [Detector: la escucha está apagada · {n} reunión(es) esperando en la cola]. "
            "Antes de contestar cualquier otra cosa, relanzá el detector (paso 4 de «Al arrancar»).")


def bita(sub):
    r = subprocess.run([sys.executable, os.path.join(AQUI, "bitacora.py"), sub],
                       capture_output=True, text=True, timeout=10)
    return r.stdout.strip()


def main():
    data = json.load(sys.stdin)
    tp = data.get("transcript_path")
    if not tp or not os.path.exists(tp):
        return
    if not escucha_activa(tp):
        return
    sesion = os.path.join(AQUI, "..", "sesion.md")
    if os.path.exists(sesion):
        with open(sesion, encoding="utf-8") as f:
            cuerpo = f.read()
    else:
        cuerpo = "AVISO: no se encontró sesion.md junto a la skill procesar-reunion."
    ctx = "\n\n".join([f"[Hook: contexto restaurado tras {data.get('source','compact')}]", estado_detector(), cuerpo,
                       bita("hoy"), bita("abiertas")])
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": ctx}},
                     ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        log(traceback.format_exc())
    sys.exit(0)
