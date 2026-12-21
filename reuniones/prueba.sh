#!/usr/bin/env bash
# Chequeos en seco de Reuniones: sin Granola, sin red, sin tocar tu config real.
# Usa una carpeta temporal como HOME de prueba (GRANOLA_WATCH_CONF). Sale 0 si todo anda.
set -uo pipefail
AQUI="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
export GRANOLA_WATCH_CONF="$T/conf" BITACORA_PATH="$T/bitacora.jsonl"
mkdir -p "$T/conf"; cp "$AQUI/rutas.ejemplo.json" "$T/conf/rutas.ejemplo.json"
# el ejemplo trae "_ejemplo": true (el detector lo rechaza); para probar se lo sacamos
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); [d.pop(k) for k in ("_ejemplo","_ejemplo_doc")]; json.dump(d,open(sys.argv[2],"w"))' "$AQUI/rutas.ejemplo.json" "$T/conf/rutas.json"
FALLAS=0
ok()  { echo "ok   $*"; }
mal() { echo "FALLA $*"; FALLAS=$((FALLAS+1)); }
chequear() { local nombre="$1"; shift; if "$@" >"$T/out" 2>&1; then ok "$nombre"; else mal "$nombre"; sed 's/^/     /' "$T/out"; fi; }

for f in "$AQUI"/*.py "$AQUI"/watcher/*.py "$AQUI"/sesion/*.py; do
  chequear "py_compile $(basename "$f")" python3 -m py_compile "$f"
done
chequear "bash -n instalar.sh" bash -n "$AQUI/instalar.sh"
chequear "bash -n prueba.sh" bash -n "$AQUI/prueba.sh"
chequear "--help granola_watch" python3 "$AQUI/watcher/granola_watch.py" --help
chequear "--help granola-ledger" python3 "$AQUI/granola-ledger.py" --help
chequear "--help bitacora" python3 "$AQUI/sesion/bitacora.py" --help

# filtro de privadas: el título privado se detecta sin bajar nada
out="$(python3 "$AQUI/watcher/granola_watch.py" --dry-run --titulo-prueba "Charla personal con alguien" 2>&1)"
case "$out" in *fuera-de-perimetro*) ok "título privado detectado" ;; *) mal "título privado: $out" ;; esac
out="$(python3 "$AQUI/watcher/granola_watch.py" --dry-run --titulo-prueba "Reunión Cliente Ejemplo" 2>&1)"
case "$out" in *"NO es privado"*) ok "título normal pasa" ;; *) mal "título normal: $out" ;; esac

# rutas.json de ejemplo sin editar: el detector se niega con un mensaje claro
mkdir -p "$T/ejemplo"; cp "$AQUI/rutas.ejemplo.json" "$T/ejemplo/rutas.json"
out="$(GRANOLA_WATCH_CONF="$T/ejemplo" python3 "$AQUI/watcher/granola_watch.py" --escuchar --dry-run 2>&1)"
case "$out" in *"sigue siendo el de ejemplo"*) ok "rutas.json de ejemplo sin editar: no procesa" ;; *) mal "rutas de ejemplo: $out" ;; esac

# sin rutas.json no se procesa nada
out="$(GRANOLA_WATCH_CONF="$T/vacio" python3 "$AQUI/watcher/granola_watch.py" --escuchar --dry-run 2>&1)"
case "$out" in *"no puedo leer"*) ok "sin rutas.json avisa y no procesa" ;; *) mal "sin rutas.json: $out" ;; esac

# dry-run sin login de Granola: mensaje claro y sin traceback
echo '{"seeded": true, "seen": {}, "pending": {}}' > "$T/conf/state.json"
out="$(HOME="$T" python3 "$AQUI/watcher/granola_watch.py" --escuchar --dry-run 2>&1)"
case "$out" in *"Traceback"*) mal "dry-run sin login: traceback" ;; *"login"*|*"token"*) ok "dry-run sin login: mensaje claro" ;; *) mal "dry-run sin login: $out" ;; esac

# ledger: ida y vuelta
# El título viaja por archivo (lo deja el detector), nunca por la línea de comandos.
L="python3 $AQUI/granola-ledger.py"
mkdir -p "$T/conf/transcripts"
printf '%s' 'Proyecto Demo kickoff $(touch /tmp/pwn) "x"' > "$T/conf/transcripts/prueba-1.titulo.txt"
$L add --id prueba-1 --fecha 2026-01-01 --estado procesada >/dev/null
out="$($L check prueba-1)"; case "$out" in YA*procesada*) ok "ledger add --id lee el título del archivo" ;; *) mal "ledger check: $out" ;; esac
out="$($L ruta --id prueba-1)"; case "$out" in *"Proyectos/Proyecto Demo"*) ok "ledger ruta --id" ;; *) mal "ledger ruta: $out" ;; esac
printf '%s' 'algo confidencial' > "$T/conf/transcripts/priv-1.titulo.txt"
$L ruta --id priv-1 | grep -q fuera-de-perimetro && ok "ledger privada" || mal "ledger privada"
# una privada nunca guarda título, aunque llegue con otro estado
$L add --id priv-2 --fecha 2026-01-01 --titulo "charla personal" --estado procesada >/dev/null 2>&1
out="$($L list --json)"
case "$out" in *"charla personal"*) mal "ledger guardó el título de una privada" ;; *) ok "ledger no guarda el título de una privada" ;; esac
# id inválido
$L ruta --id '../../x' >/dev/null 2>&1 && mal "ledger acepta un id inválido" || ok "ledger rechaza un id inválido"
# por-ubicar exige artefactos
$L add --id pu-1 --fecha 2026-01-01 --titulo "algo sin ruta" --estado por-ubicar >/dev/null 2>&1 \
  && mal "ledger acepta por-ubicar sin artefacto" || ok "ledger rechaza por-ubicar sin artefacto"
$L add --id pu-2 --fecha 2026-01-01 --titulo "algo sin ruta" --estado por-ubicar --artefacto n.md >/dev/null 2>&1 \
  && ok "ledger acepta por-ubicar con artefacto" || mal "ledger rechaza por-ubicar con artefacto"
# ledger con permisos 600
[ "$(stat -f %Lp "$T/conf/ledger.jsonl" 2>/dev/null || stat -c %a "$T/conf/ledger.jsonl")" = "600" ] && ok "ledger con permisos 600" || mal "permisos del ledger"

# detector: un id con caracteres raros se descarta (arma rutas)
out="$(python3 - "$AQUI/watcher" <<'PY'
import sys, os
sys.path.insert(0, sys.argv[1])
import granola_watch as g
g.granola_mcp.call = lambda *a, **k: ('<meeting id="../../etc/x" title="a" meeting_at="2026-01-01T10:00:00Z"/>'
                                       '<meeting id="ok-123_A" title="b" meeting_at="2026-01-01T10:00:00Z"/>')
print("RESULTADO", sorted(m["id"] for m in g.buscar_reuniones("2026-01-01")))
PY
)"
out="$(printf '%s\n' "$out" | sed -n 's/^RESULTADO //p')"
case "$out" in "['ok-123_A']") ok "id inválido descartado en buscar_reuniones" ;; *) mal "buscar_reuniones: $out" ;; esac

# bitácora
python3 "$AQUI/sesion/bitacora.py" anotar prueba-1 --estado publicada --titulo "Prueba" --proyecto demo --clave reunion-prueba-1 >/dev/null
python3 "$AQUI/sesion/bitacora.py" abiertas | grep -q reunion-prueba-1 && ok "bitácora abiertas" || mal "bitácora abiertas"

# ningún bloque de shell de los docs lleva el título en un comando
out="$(python3 - "$AQUI" <<'PY'
import re, sys, os
aqui = sys.argv[1]
malos = []
for rel in ("skill/procesar-reunion/SKILL.md", "skill/procesar-reunion/sesion.md", "README.md"):
    t = open(os.path.join(aqui, rel), encoding="utf-8").read()
    for m in re.finditer(r"```(bash|sh|shell)\n(.*?)```", t, re.S):
        if re.search(r"<t[ií]tulo>|\$\{?TITULO\}?|\{\{TITULO\}\}", m.group(2)):
            malos.append(rel)
print("\n".join(malos))
PY
)"
[ -z "$out" ] && ok "ningún comando documentado lleva el título" || mal "título en un comando de: $out"

# instalar / desinstalar en un HOME temporal, sin launchd
H="$T/home"; mkdir -p "$H"
if HOME="$H" bash "$AQUI/instalar.sh" --yes --sin-launchd --nombre PRUEBA >"$T/inst.out" 2>&1; then ok "instalar.sh en HOME temporal"; else mal "instalar.sh"; sed 's/^/     /' "$T/inst.out"; fi
[ -f "$H/.claude/skills/procesar-reunion/SKILL.md" ] && [ -f "$H/.local/share/granola-watch/granola_watch.py" ] && ok "skill y detector instalados" || mal "faltan archivos instalados"
grep -q '"_ejemplo"' "$H/.config/granola-watch/rutas.json" && ok "rutas.json de ejemplo con la marca _ejemplo" || mal "rutas.json sin marca"
grep -q 'hook_compact.py"' "$T/inst.out" && ok "el hook impreso va como string JSON" || mal "hook impreso"
HOME="$H" bash "$AQUI/instalar.sh" --yes --sin-launchd >/dev/null 2>&1 && ok "instalar.sh se puede repetir" || mal "instalar.sh repetido"
# no instala ni borra dentro de un repo git
if HOME="$H" bash "$AQUI/instalar.sh" --yes --sin-launchd --watcher-dir "$AQUI/watcher" >/dev/null 2>&1; then mal "instalar.sh aceptó --watcher-dir dentro del repo"; else ok "instalar.sh rechaza --watcher-dir dentro del repo"; fi
HOME="$H" bash "$AQUI/instalar.sh" --desinstalar --sin-launchd >/dev/null 2>&1 || true
[ ! -e "$H/.claude/skills/procesar-reunion" ] && [ ! -e "$H/.local/share/granola-watch" ] && ok "desinstalar saca skill y detector" || mal "desinstalar"
[ -f "$H/.config/granola-watch/rutas.json" ] && ok "desinstalar deja tus datos" || mal "desinstalar borró datos"

# privacidad del repo: ninguna ruta absoluta de nadie en lo que se instala
if grep -rIl -E '/Users/[a-z]|/home/[a-z]|Cloud''Storage' "$AQUI" --include='*.py' --include='*.sh' --include='*.md' --include='*.json' --include='*.plist' | grep -v prueba.sh | grep -q .; then
  mal "hay rutas absolutas personales"; else ok "sin rutas absolutas personales"; fi

echo; [ "$FALLAS" -eq 0 ] && echo "todo bien" || echo "$FALLAS falla(s)"
exit "$FALLAS"
