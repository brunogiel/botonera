#!/usr/bin/env bash
# Instalador de Reuniones (de Granola a tarjetas en la botonera). macOS.
# Copia el skill, copia el detector, deja tu config de ejemplo y carga el launchd. No toca nada más:
# no edita settings.json de Claude Code (el bloque del hook se imprime al final) ni nada de la botonera.
# Se puede correr más de una vez.
#
# Uso:
#   ./instalar.sh                      instala todo (el launchd solo si ya hiciste el login de Granola
#                                      Y editaste tu rutas.json: con el de ejemplo no se carga)
#   ./instalar.sh --login              instala y arranca el login de Granola (te muestra un link y un código)
#   ./instalar.sh --desinstalar        saca el launchd, el skill y el detector (tus datos quedan)
#   ./instalar.sh --desinstalar --purgar-datos   además borra ~/.config/granola-watch (token, ledger, transcripts)
#
# Opciones:
#   --nombre <NOMBRE>      cómo te nombran los botones de las tarjetas, en mayúsculas (default: USUARIO)
#   --skill-dir <dir>      dónde instalar el skill (default ~/.claude/skills/procesar-reunion)
#   --watcher-dir <dir>    dónde instalar el detector (default ~/.local/share/granola-watch)
#   --botonera-dir <dir>   dónde está el skill botonera ya instalado (default ~/.claude/skills/botonera)
#   --sin-launchd          no carga el launchd (queda el plist listo para cargar a mano)
#   --yes                  sin preguntas: pisa el skill si ya existe (tu rutas.json y tus datos no se tocan)
#   -h, --help             esta ayuda
set -euo pipefail

AQUI="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LABEL="com.botonera.granola-cola"

SKILL_DIR="$HOME/.claude/skills/procesar-reunion"
WATCHER_DIR="$HOME/.local/share/granola-watch"
BOTONERA_DIR="$HOME/.claude/skills/botonera"
CONF="$HOME/.config/granola-watch"
AGENTS_DIR="$HOME/Library/LaunchAgents"
NOMBRE="USUARIO"
LOGIN=0
SIN_LAUNCHD=0
DESINSTALAR=0
PURGAR=0
SI=0

die() { echo "error: $*" >&2; exit 1; }
info() { echo "· $*"; }
aviso() { echo "aviso: $*" >&2; }
ayuda() { awk 'NR>1 && /^#/ {print; next} NR>1 {exit}' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; }

while [ $# -gt 0 ]; do
  case "$1" in
    --nombre)       [ $# -ge 2 ] || die "--nombre necesita un valor"; NOMBRE="$2"; shift 2 ;;
    --skill-dir)    [ $# -ge 2 ] || die "--skill-dir necesita un valor"; SKILL_DIR="$2"; shift 2 ;;
    --watcher-dir)  [ $# -ge 2 ] || die "--watcher-dir necesita un valor"; WATCHER_DIR="$2"; shift 2 ;;
    --botonera-dir) [ $# -ge 2 ] || die "--botonera-dir necesita un valor"; BOTONERA_DIR="$2"; shift 2 ;;
    --login)        LOGIN=1; shift ;;
    --sin-launchd)  SIN_LAUNCHD=1; shift ;;
    --desinstalar)  DESINSTALAR=1; shift ;;
    --purgar-datos) PURGAR=1; shift ;;
    --yes|-y)       SI=1; shift ;;
    -h|--help)      ayuda; exit 0 ;;
    *)              die "opción desconocida: $1 (probá --help)" ;;
  esac
done

# El nombre va a un archivo y a los botones: solo letras, números y guion bajo.
NOMBRE="$(printf '%s' "$NOMBRE" | tr '[:lower:]' '[:upper:]')"
case "$NOMBRE" in
  ""|*[!A-Z0-9_]*) die "--nombre solo admite letras (sin tildes), números y guion bajo" ;;
esac
[ "$PURGAR" -eq 0 ] || [ "$DESINSTALAR" -eq 1 ] || die "--purgar-datos solo va con --desinstalar"

PLIST="$AGENTS_DIR/$LABEL.plist"
UID_N="$(id -u)"

lanzar_bootout() { launchctl bootout "gui/$UID_N/$LABEL" >/dev/null 2>&1 || true; }

# ruta como se muestra en los .md: ~/... si está bajo $HOME y no tiene espacios
mostrar_ruta() {
  case "$1" in
    "$HOME"/*) local r="~/${1#"$HOME"/}"; case "$r" in *" "*) printf '%s' "$1" ;; *) printf '%s' "$r" ;; esac ;;
    *) printf '%s' "$1" ;;
  esac
}

# true si el directorio es (o está dentro de) un repo git, o es parte de este repo: ahí no se instala ni se borra.
dentro_de_repo() {
  local d
  d="$(python3 -c 'import os,sys; print(os.path.realpath(sys.argv[1]))' "$1" 2>/dev/null)" || d="$1"
  case "$d" in /*) ;; *) d="$PWD/$d" ;; esac
  case "$d" in "$AQUI"|"$AQUI"/*) return 0 ;; esac
  while [ -n "$d" ] && [ "$d" != "/" ]; do
    [ -e "$d/.git" ] && return 0
    d="$(dirname "$d")"
  done
  return 1
}

# --- desinstalar ----------------------------------------------------------------------------------
if [ "$DESINSTALAR" -eq 1 ]; then
  if [ "$(uname)" = "Darwin" ]; then lanzar_bootout; fi
  [ ! -e "$PLIST" ] || { rm -f "$PLIST"; info "saqué $PLIST"; }
  if [ -d "$SKILL_DIR" ]; then
    grep -q '^name: procesar-reunion' "$SKILL_DIR/SKILL.md" 2>/dev/null \
      || die "$SKILL_DIR no parece el skill procesar-reunion: no lo borro"
    ! dentro_de_repo "$SKILL_DIR" || die "$SKILL_DIR está dentro de un repo git: no lo borro"
    rm -rf "$SKILL_DIR"; info "saqué $SKILL_DIR"
  fi
  if [ -d "$WATCHER_DIR" ]; then
    [ -f "$WATCHER_DIR/granola_watch.py" ] || die "$WATCHER_DIR no parece el detector: no lo borro"
    ! dentro_de_repo "$WATCHER_DIR" || die "$WATCHER_DIR está dentro de un repo git o es una carpeta de este repo: no lo borro"
    rm -rf "$WATCHER_DIR"; info "saqué $WATCHER_DIR"
  fi
  if [ "$PURGAR" -eq 1 ]; then
    rm -rf "$CONF"; info "borré $CONF (token, ledger, bitácora, transcripts)"
  else
    info "tus datos siguen en $CONF (token, ledger, rutas.json, transcripts). Para borrarlos: ./instalar.sh --desinstalar --purgar-datos"
  fi
  echo "Listo. Si registraste el hook en Claude Code, sacalo a mano de tu settings.json."
  exit 0
fi

# --- chequeos ---------------------------------------------------------------------------------------
command -v python3 >/dev/null 2>&1 || die "no encuentro python3 (hace falta la versión 3.9 o más nueva)"
python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)' \
  || die "hace falta python3 3.9 o más nuevo"
PYTHON="$(command -v python3)"
[ -f "$AQUI/watcher/granola_watch.py" ] || die "no encuentro $AQUI/watcher/granola_watch.py: corré el instalador desde la carpeta reuniones/ del repo"
[ -f "$AQUI/skill/procesar-reunion/SKILL.md" ] || die "no encuentro el skill en $AQUI/skill/procesar-reunion"
[ -f "$AQUI/rutas.ejemplo.json" ] || die "falta rutas.ejemplo.json"

if [ ! -f "$BOTONERA_DIR/armar.py" ]; then
  aviso "no encuentro la botonera en $BOTONERA_DIR (hace falta armar.py). Instalala antes con ./install.sh desde la raíz del repo, o pasá --botonera-dir."
fi

! dentro_de_repo "$WATCHER_DIR" || die "--watcher-dir ($WATCHER_DIR) está dentro de un repo git o es una carpeta de este repo: elegí otra"
! dentro_de_repo "$SKILL_DIR" || die "--skill-dir ($SKILL_DIR) está dentro de un repo git o es una carpeta de este repo: elegí otra"

SKILL_MOSTRAR="$(mostrar_ruta "$SKILL_DIR")"
WATCHER_MOSTRAR="$(mostrar_ruta "$WATCHER_DIR")"
BOTONERA_MOSTRAR="$(mostrar_ruta "$BOTONERA_DIR")"

# --- skill ------------------------------------------------------------------------------------------
copiar=1
if [ -e "$SKILL_DIR" ]; then
  if [ "$SI" -eq 1 ]; then
    info "ya existe $SKILL_DIR: lo piso (--yes)"
  elif [ -t 0 ]; then
    read -r -p "Ya existe $SKILL_DIR. ¿Lo piso? [s/N]: " r
    case "$r" in s|S|si|SI|sí|Sí|y|Y|yes) ;; *) copiar=0 ;; esac
  else
    die "ya existe $SKILL_DIR y no hay terminal para preguntar (usá --yes para pisarlo)"
  fi
fi
if [ "$copiar" -eq 1 ]; then
  mkdir -p "$SKILL_DIR/sesion"
  cp "$AQUI/skill/procesar-reunion/"*.md "$SKILL_DIR/"
  cp "$AQUI/granola-ledger.py" "$SKILL_DIR/"
  cp "$AQUI/sesion/bitacora.py" "$AQUI/sesion/hook_compact.py" "$SKILL_DIR/sesion/"
  python3 - "$SKILL_DIR" "$SKILL_MOSTRAR" "$WATCHER_MOSTRAR" "$BOTONERA_MOSTRAR" <<'PY'
import pathlib, sys
carpeta = pathlib.Path(sys.argv[1])
cambios = [("~/.claude/skills/procesar-reunion", sys.argv[2]),
           ("~/.local/share/granola-watch", sys.argv[3]),
           ("~/.claude/skills/botonera", sys.argv[4])]
for f in carpeta.glob("*.md"):
    t = f.read_text(encoding="utf-8")
    for viejo, nuevo in cambios:
        t = t.replace(viejo, nuevo)
    f.write_text(t, encoding="utf-8")
PY
  chmod 755 "$SKILL_DIR/granola-ledger.py" "$SKILL_DIR/sesion/bitacora.py" "$SKILL_DIR/sesion/hook_compact.py"
  info "skill instalado en $SKILL_DIR"
else
  info "dejo el skill como está en $SKILL_DIR"
fi

# --- detector (fuera de carpetas sincronizadas, para que launchd lo lea sin permisos extra) -----------
mkdir -p "$WATCHER_DIR" "$CONF" "$CONF/extraccion"
chmod 700 "$CONF" "$CONF/extraccion"
cp "$AQUI/watcher/granola_watch.py" "$AQUI/watcher/granola_mcp.py" "$AQUI/granola-ledger.py" "$WATCHER_DIR/"
chmod 755 "$WATCHER_DIR/granola_watch.py" "$WATCHER_DIR/granola_mcp.py" "$WATCHER_DIR/granola-ledger.py"
info "detector instalado en $WATCHER_DIR"

# --- tu config --------------------------------------------------------------------------------------
if [ ! -f "$CONF/rutas.json" ]; then
  cp "$AQUI/rutas.ejemplo.json" "$CONF/rutas.json"
  chmod 600 "$CONF/rutas.json"
  info "dejé un rutas.json de ejemplo en $CONF/rutas.json"
  aviso "editalo ANTES de dejar correr el detector: la lista _privados.patrones decide qué reuniones no se abren nunca, y las rutas dicen dónde va cada nota. Después borrá la línea \"_ejemplo\": sin eso no se carga el launchd ni el detector abre nada."
else
  info "ya tenés $CONF/rutas.json: no lo toco"
fi
if [ ! -f "$CONF/usuario.txt" ] || [ "$NOMBRE" != "USUARIO" ]; then
  printf '%s\n' "$NOMBRE" > "$CONF/usuario.txt"
  info "nombre para los botones: $NOMBRE (en $CONF/usuario.txt)"
fi

# --- launchd ----------------------------------------------------------------------------------------
SOLO_MAC=1
if [ "$(uname)" != "Darwin" ]; then
  SOLO_MAC=0
  SIN_LAUNCHD=1
  aviso "launchd es solo de macOS: no armo el plist. En este sistema corré a mano, cada 2 minutos, python3 $WATCHER_DIR/granola_watch.py --encolar (cron o systemd timer)."
fi

CON_TOKEN=0
[ -f "$CONF/token.json" ] && CON_TOKEN=1

# rutas.json sin editar: todavía trae la marca "_ejemplo": true
EJEMPLO=0
if grep -Eq '"_ejemplo"[[:space:]]*:[[:space:]]*true' "$CONF/rutas.json" 2>/dev/null; then EJEMPLO=1; fi

if [ "$LOGIN" -eq 1 ]; then
  info "login de Granola: abrí el link que sigue y poné el código"
  GRANOLA_WATCH_CONF="$CONF" python3 "$WATCHER_DIR/granola_mcp.py" login
  [ -f "$CONF/token.json" ] && CON_TOKEN=1
fi

if [ "$SOLO_MAC" -eq 1 ]; then
  mkdir -p "$AGENTS_DIR"
  python3 - "$AQUI/watcher/$LABEL.plist" "$PLIST" "$PYTHON" "$WATCHER_DIR" "$HOME" "$BOTONERA_DIR" <<'PY'
import sys
from xml.sax.saxutils import escape
src, dst, python, watcher, home, botonera = sys.argv[1:7]
t = open(src, encoding="utf-8").read()
for marca, valor in (("__PYTHON__", python), ("__WATCHER_DIR__", watcher),
                     ("__HOME__", home), ("__BOTONERA_DIR__", botonera)):
    t = t.replace(marca, escape(valor))
open(dst, "w", encoding="utf-8").write(t)
PY
  if command -v plutil >/dev/null 2>&1; then plutil -lint "$PLIST" >/dev/null || die "el plist quedó mal formado: $PLIST"; fi
  info "plist en $PLIST"
fi

if [ "$SIN_LAUNCHD" -eq 1 ]; then
  info "no cargo el launchd (--sin-launchd o no es macOS)"
elif [ "$EJEMPLO" -eq 1 ]; then
  info "no cargo el launchd todavía: $CONF/rutas.json sigue siendo el de ejemplo (tiene \"_ejemplo\": true)."
  echo "    Editá _privados.patrones y las rutas, borrá esa línea y volvé a correr: ./instalar.sh --yes"
elif [ "$CON_TOKEN" -eq 0 ]; then
  info "no cargo el launchd todavía: falta el login de Granola. Hacelo y volvé a correr este instalador:"
  echo "    python3 $WATCHER_DIR/granola_mcp.py login   y después   ./instalar.sh --yes"
else
  lanzar_bootout
  launchctl bootstrap "gui/$UID_N" "$PLIST"
  info "launchd cargado ($LABEL): detecta cada 2 minutos. La primera pasada solo siembra: marca como vistas las reuniones que ya existen."
fi

# El comando va como string JSON y, si la ruta trae algo raro, entrecomillada para el shell.
HOOK_LINEA="$(python3 - "$SKILL_MOSTRAR/sesion/hook_compact.py" <<'PY'
import json, os, re, shlex, sys
p = sys.argv[1]
if not re.fullmatch(r"[~A-Za-z0-9_./@%+=:,-]+", p):
    p = shlex.quote(os.path.expanduser(p))
print(json.dumps("python3 " + p))
PY
)"
cat <<PASOS

Listo. Lo que falta, en orden:

1. Editá $CONF/rutas.json (privadas y rutas) y borrá la línea "_ejemplo". El detector no abre nada sin esa lista.
2. Si no hiciste el login de Granola:  python3 $WATCHER_DIR/granola_mcp.py login   y después ./instalar.sh --yes otra vez.
3. Opcional, recomendado: que la conversación recupere el hilo al compactarse. Sumá esto a ~/.claude/settings.json:

   "hooks": { "SessionStart": [ { "matcher": "compact|resume",
     "hooks": [ { "type": "command", "command": $HOOK_LINEA } ] } ] }

4. Abrí una conversación de Claude Code nueva y escribile:  leé $SKILL_MOSTRAR/sesion.md y tomá ese rol
   (la guía completa está en reuniones/README.md).

Para apagar todo:  ./instalar.sh --desinstalar
PASOS
