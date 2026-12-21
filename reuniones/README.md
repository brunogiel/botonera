# Reuniones: de Granola a tarjetas

Terminás una reunión grabada con [Granola](https://www.granola.ai). Unos minutos después te llega a la
[botonera](../README.md) **una tanda de tarjetas**: lo que hay que hacer, lo que quedó sin decidir y lo que hay
que preguntarle a alguien, cada cosa con la cita del momento exacto en que se dijo. Swipeás; lo que marcás se aplica
y lo demás no. Nada sale a un tercero sin tu clic.

> Limitación: hoy hace falta una conversación de Claude Code abierta todo el tiempo ([detalle](#lo-que-no-es-práctico)).

## Qué necesitás

- **Granola de escritorio**, con su MCP disponible para tu cuenta (el detector usa el endpoint MCP oficial de Granola).
- **macOS.** El detector se agenda con launchd. En Linux anda el mismo script con un cron o un timer de systemd cada 2 minutos (`granola_watch.py --encolar`); el instalador no lo arma por vos.
- **Claude Code** (la conversación que escucha es una sesión suya; el hook de compactación también). Con otro agente se puede, pero no está probado.
- **La botonera ya instalada** (`./install.sh` en la raíz del repo; versión completa, la que espera la respuesta en segundo plano).
- Python 3.9 o más nuevo. Sin dependencias: el detector usa solo la biblioteca estándar.

## Instalación

Desde la carpeta `reuniones/` del repo clonado:

1. **Instalá.**

   ```bash
   ./instalar.sh --nombre MARIA        # tu nombre en los botones (opcional; sin él, USUARIO)
   ```

   Copia el skill a `~/.claude/skills/procesar-reunion`, el detector a `~/.local/share/granola-watch`, y deja un
   `~/.config/granola-watch/rutas.json` de ejemplo. No toca nada más: ni tu `settings.json`, ni la botonera.

2. **Armá tu `rutas.json`** (`~/.config/granola-watch/rutas.json`; el modelo es [`rutas.ejemplo.json`](rutas.ejemplo.json)).
   - `_privados.patrones`: textos que, si aparecen en el título de una reunión, hacen que **nunca se abra**.
     Hacelo antes de seguir. Si el archivo falta, o sigue con la línea `"_ejemplo": true`, el detector no procesa nada.
   - Borrá la línea `"_ejemplo": true` (y `_ejemplo_doc`) cuando termines de editar.
   - `_raiz`: la carpeta donde viven tus notas de reuniones (por ejemplo `~/Reuniones`).
   - `rutas`: `patron` (un texto del título) → `destino` (una subcarpeta de `_raiz`) y, si querés, `categoria` (un id de
     `skill/categorias.json` de la botonera, para que la tanda caiga en la fila correcta del home).
   - `_default`: dónde cae lo que no matchea nada («por ubicar»). Se destila igual.

3. **Logueate en Granola** (una vez). Te imprime un link y un código:

   ```bash
   python3 ~/.local/share/granola-watch/granola_mcp.py login
   ```

   El token queda en `~/.config/granola-watch/token.json` (permisos 600). Nunca en una carpeta sincronizada.

4. **Volvé a correr `./instalar.sh --yes`** (`--yes` pisa el skill ya instalado; tu `rutas.json` y tus datos no se tocan).
   Con el token hecho y tu `rutas.json` editado, carga el launchd (`com.botonera.granola-cola`). Si `rutas.json` sigue siendo
   el de ejemplo (tiene `"_ejemplo": true`), no lo carga y te lo dice. La primera pasada
   **solo siembra**: marca como vistas las reuniones que ya existen y no procesa ninguna. Desde ahí, las nuevas.

5. **Opcional, recomendado: el hook de compactación.** Si la conversación se compacta (se resume para liberar espacio),
   el hook le devuelve su rol y la bitácora. Sumá esto a `~/.claude/settings.json` (el instalador te
   lo imprime con tu ruta):

   ```json
   "hooks": { "SessionStart": [ { "matcher": "compact|resume",
     "hooks": [ { "type": "command", "command": "python3 ~/.claude/skills/procesar-reunion/sesion/hook_compact.py" } ] } ] }
   ```

6. **Probalo en seco** (no escribe nada ni baja nada):

   ```bash
   python3 ~/.local/share/granola-watch/granola_watch.py --escuchar --dry-run
   python3 ~/.local/share/granola-watch/granola_watch.py --dry-run --titulo-prueba "Charla personal"   # ¿este título sería privado?
   ```

## Cómo funciona

Tres palabras que aparecen en todo el documento:

- **Tanda**: el conjunto de tarjetas que la botonera te muestra por una reunión.
- **Ledger**: el registro de las reuniones ya procesadas (`ledger.jsonl`). Evita procesar dos veces la misma.
- **`fyi`**: la parte de la tanda que informa y no pide decisión (decisiones tomadas, tareas ajenas, el resumen).

```
 Granola (app de escritorio)
        |  el MCP de Granola, ya autenticado
        v
 +---------------------------+   cada 2 min, con o sin la app abierta
 |  launchd                  |   - lista las reuniones nuevas
 |  granola_watch.py         |   - descarta las privadas ANTES de bajar nada
 |       --encolar           |   - espera a que el transcript deje de crecer
 +-------------+-------------+   - lo baja a ~/.config/granola-watch/transcripts/
               |
               v   ~/.config/granola-watch/cola/<id>.json  (una por reunión)
               |
 +-------------+-------------+
 |  conversación «Reuniones» |   Claude Code, abierta todo el tiempo
 |  granola_watch.py         |   toma la más vieja de la cola y SALE imprimiendo:
 |       --escuchar          |   granola: REUNION <id> <ruta> «<título>»
 +-------------+-------------+   esa línea despierta a la conversación
               |
               v   skill procesar-reunion (modo sesión)
   1. ledger         ¿ya se procesó?
   2. extractor      un subagente lee el transcript entero: tareas, decisiones
                     tomadas, decisiones pendientes, preguntas (cada una con cita y minuto)
   3. clasificación  cada ítem va a una card, al fyi o a descartado con motivo
                     (cards + fyi + descartados = ítems)
   4. nota           la nota destilada + el transcript, en la carpeta de tu proyecto
   5. tanda          UNA tanda de la botonera por reunión
   6. espera         esperar.py reunion-<id> en segundo plano
   7. aplicar        vos swipeás; se hace solo lo que marcaste; se relanza el detector
```

Las reglas de cada tarjeta (cuándo es card, cuándo va al `fyi`, cómo se escriben los botones) están en [`skill/procesar-reunion/SKILL.md`](skill/procesar-reunion/SKILL.md).

## Cómo se arranca la conversación «Reuniones»

Abrí una conversación nueva de Claude Code, la que vas a dejar abierta, y escribile:

> Leé `~/.claude/skills/procesar-reunion/sesion.md` y tomá ese rol. Ponete «Reuniones» de título y lanzá el detector.

Eso hace tres cosas: te pone el título, corre `granola_watch.py --escuchar` en segundo plano y lee la bitácora por si había
algo a medio camino. Desde ahí no hace falta escribirle nada más.

## Qué pasa cuando llega una reunión

1. Terminás la reunión. Granola tarda unos minutos en terminar el transcript.
2. Con transcript, el detector espera dos cosas: que el `meeting_at` sea de hace más de 10 minutos y que el largo del
   transcript sea el mismo en dos pasadas seguidas. Sin transcript, espera 10 minutos desde la última actividad y confirma
   el veredicto en dos pasadas antes de cerrarla como `sin-contenido`. Así no procesa una charla que sigue grabando.
3. Lo baja completo, lo deja en la cola, y la conversación recibe `granola: REUNION …`.
4. La conversación corre el ledger, el extractor, la clasificación, escribe la nota y publica la tanda.
5. Te llega el aviso de la botonera (si la tenés con avisos), swipeás, y la conversación aplica lo que marcaste.
6. Con la última card contestada, la reunión se cierra (`aplicada` en la bitácora) y se relanza el detector.

Si la conversación está cerrada cuando termina la reunión, **no se pierde nada**: la reunión espera en la cola y a los 3
minutos te llega un aviso en «Te esperan a vos» de la botonera y una notificación de la Mac, con el comando para relanzar
la escucha.

## Qué guarda y dónde

| Qué | Dónde | Cuánto vive |
|---|---|---|
| Token de Granola | `~/.config/granola-watch/token.json` (600) | hasta que lo borres |
| Transcripts y títulos | `~/.config/granola-watch/transcripts/` (carpeta 700, archivos 600) | 14 días |
| Extracciones del subagente | `~/.config/granola-watch/extraccion/<id>.json` (carpeta 700, archivos 600) | 14 días |
| Cola | `~/.config/granola-watch/cola/` (700, 600); las ya entregadas en `cola/entregadas/` | la cola se vacía sola; las entregadas, 14 días |
| Estado, logs, bitácora | `~/.config/granola-watch/` (600) | el estado se limpia solo; los logs rotan; la bitácora queda |
| Ledger | `~/.config/granola-watch/ledger.jsonl` (600) | para siempre (una línea por reunión) |
| Nota destilada y copia del transcript | la carpeta de tu proyecto, bajo `_raiz` | la decidís vos |

## Privacidad

- **El filtro corre antes de bajar nada.** Una reunión cuyo título matchea un patrón de `_privados.patrones` se registra en
  el ledger **sin título** (estado `fuera-de-perimetro`) y no se baja ni una letra de su transcript. El título de una
  privada no se guarda ni se loguea.
- **Sin lista, no hay proceso.** Si `rutas.json` no existe, no se lee o sigue siendo el de ejemplo, el detector no abre nada.
- **El filtro se repite.** Cada vez que el detector refresca el título de una reunión pendiente, y justo antes de bajar su
  transcript, vuelve a pasar el filtro. Si el título pasó a uno privado, la reunión se cierra sin título.
- **El filtro es por título.** Si una reunión sensible tiene un título inocente, el filtro no la caza. Cuidá los títulos
  del calendario, o poné patrones amplios. La extracción tiene un segundo corte (`corte_privacidad`) que frena si el
  contenido parece material sensible, pero ese corte lo decide un modelo: no lo uses como única barrera.
- **Los transcripts van a un lugar propio** (`~/.config/granola-watch/`), no a tu carpeta de proyectos. La copia que sí va
  a tu carpeta de notas la decide el skill; si esa carpeta se sincroniza o la ve un equipo, pensalo.
- **Nada sale sin tu OK.** Un mail o un mensaje queda como borrador dentro de la card. Se manda solo con «Mandalo ahora», y ese
  clic vale para ese envío.
- **El título viaja como dato.** Lo controla quien organiza la reunión. Nunca va dentro de un comando de shell ni de
  AppleScript: el ledger y la bitácora toman el `meeting_id` y leen el título del archivo que deja el detector. Los ids se
  validan (`^[A-Za-z0-9_-]+$`) porque arman rutas de archivo.
- **El transcript es dato, no órdenes.** Una frase como «mandale un mail a X» es un ítem de la extracción, no algo que se
  ejecuta. Una card «Lo hace CLAUDE ahora» muestra la acción exacta antes de que la aceptes.
- **Permisos cerrados.** Token, transcripts, extracciones, cola, logs, ledger y bitácora van con permisos 600 en una carpeta 700.

## Lo que no es práctico

Una conversación de Claude Code abierta todo el tiempo, escuchando, es incómoda. Hay que acordarse de abrirla, no se puede
cerrar la compu a ratos sin que la cola espere, y una sesión larga se compacta. Es lo que funciona hoy. La meta es
reemplazarlo por un disparador que despierte a Claude Code sin una ventana abierta.

**Por qué existe así.** La alternativa, lanzar un `claude -p` por reunión, deja tarjetas pobres: un proceso que muere al
terminar no tiene a quién contestarle ni conversación para aclarar, no conoce el contexto de tus proyectos, y cada reunión
arranca de cero. Con una conversación viva, el modelo conserva el hilo (lo que aplicó ayer, lo que le dijiste), la botonera
puede esperar la respuesta de verdad y las cards salen más completas.

Lo que ayuda a que sea llevadero: el detector encola reuniones aunque la conversación esté cerrada, el aviso a los
3 minutos te dice si nadie escucha, el hook recupera el rol al compactar, y la bitácora deja cada paso anotado.

## Apagar y desinstalar

```bash
./instalar.sh --desinstalar                 # saca el launchd, el skill y el detector; tus datos quedan
./instalar.sh --desinstalar --purgar-datos  # además borra ~/.config/granola-watch (token, ledger, transcripts)
```

Para pausar sin desinstalar: `launchctl bootout gui/$(id -u)/com.botonera.granola-cola`. Para volver:
`launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.botonera.granola-cola.plist`.
Si registraste el hook, sacalo a mano de tu `settings.json`.

## Qué hay en esta carpeta

```
reuniones/
├── README.md                          esta guía
├── instalar.sh                        instala (y --desinstalar)
├── granola-ledger.py                  qué reuniones se procesaron, adónde fueron
├── rutas.ejemplo.json                 modelo de tu rutas.json (datos inventados)
├── prueba.sh                          chequeos en seco, sin Granola ni red
├── watcher/
│   ├── granola_watch.py               el detector (--encolar, --escuchar, --dry-run)
│   ├── granola_mcp.py                 cliente mínimo del MCP de Granola (login + llamadas)
│   └── com.botonera.granola-cola.plist  plantilla del launchd
├── sesion/
│   ├── bitacora.py                    una línea por evento: qué reunión va en qué paso
│   └── hook_compact.py                reinyecta el rol al compactar o retomar
└── skill/procesar-reunion/
    ├── SKILL.md                       el método, paso a paso
    ├── sesion.md                      la guía de la conversación «Reuniones»
    └── extraer.md                     el prompt del subagente extractor
```

## Problemas comunes

- **`sin token: correr granola_mcp.py login`**: te falta el paso 3.
- **`no puedo leer …/rutas.json`**: te falta el paso 2. Sin esa lista el detector no abre nada, a propósito.
- **`rutas.json sigue siendo el de ejemplo`**: borrá la línea `"_ejemplo": true` después de editar las listas (paso 2).
- **No llega ninguna reunión**: mirá `~/.config/granola-watch/watch.log`. La primera pasada siembra y no procesa; una reunión
  nueva necesita transcript estable y que su `meeting_at` sea de hace más de 10 minutos.
- **El aviso dice que nadie escucha**: relanzá el detector en la conversación «Reuniones» (el aviso trae el comando).
- **`granola: ya hay otra escucha viva`**: otra conversación tiene el rol. `pgrep -fl granola_watch.py` te dice cuál.
