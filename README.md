# Botonera

Un skill para tu agente de código que te junta lo que tenés que decidir y te lo deja como tarjetas para
swipear en el celu. Hay una versión fácil (una página privada de Claude) y una completa (tu propia web) que
funciona con [Claude Code](https://claude.com/claude-code), Cursor, Codex o cualquier agente que pueda
correr un comando de Python ([tabla por agente](#con-qué-agente-se-usa)). El agente
investiga y recomienda; vos elegís con un dedo. La respuesta vuelve a la sesión que preguntó, y el agente
aplica solo lo que marcaste.

<p align="center"><img src="docs/botonera.gif" width="320" alt="La botonera en el celu: el home con cuatro categorías, un mazo decidido con swipe, Editar y una opción, y el envío con confeti"></p>

## Elegí tu versión

Botonera tiene dos versiones. Las dos juntan lo que tenés que decidir en tarjetas y la respuesta vuelve a tu agente; cambia dónde viven las tarjetas.

| | **Fácil** | **Completa** |
|---|---|---|
| **Qué es** | Una página privada de Claude con tus tarjetas | Tu propia web, con PIN y avisos, y tu propia base de datos |
| **Qué necesitás** | Claude, con un plan de Claude que permita publicar páginas, y Python 3.9+ | Python 3.9+, una cuenta gratis de Supabase, un hosting estático (Vercel u otro), el CLI de Supabase y la terminal |
| **Dónde viven los datos** | En tu cuenta de Claude | En tu proyecto de Supabase |
| **Cómo entrás** | Con un link, con tu cuenta de Claude | Con la dirección de tu web y un PIN de 4 dígitos, usuario y contraseña, o cuenta con código |
| **Cómo vuelve la respuesta** | Tocás «Avisar a Claude» (en la compu), o te llega por comentario (en el celu), o escribís «listo» en el chat | Sola: el agente espera en segundo plano y aplica lo que marcaste |
| **Avisos al celu** | No | Sí (notificaciones push) |
| **Agentes** | Solo Claude | Claude Code, Cursor, Codex o cualquiera que corra Python |
| **Sesiones y Bloqueos** | Sesiones: «Mandada», «Trabajando» y «Hecha». Bloqueos: solo respuestas sin novedad hace más de 24 horas | Completos: qué hace cada sesión, lo que solo vos podés hacer y lo que murió con error |

Probá la botonera completa sin instalar nada: [demo en línea](https://brunogiel.github.io/botonera/demo/) (datos inventados de una agencia de ads; entra directo, sin PIN).

**La fácil** es para vos si usás Claude y querés ver tus pendientes en tarjetas sin armar nada. **La completa** es para vos si querés avisos en el celu, PIN, otros agentes o bots, y no te molesta usar la terminal y dos cuentas gratis.

La fácil usa el mismo diseño y las mismas tarjetas que la completa (con una derivación de su web, ver [`facil/LEEME.md`](facil/LEEME.md)). Las dos se pueden tener instaladas a la vez en máquinas distintas; en una misma máquina el skill decide cuál usar (si existe `~/.config/botonera/env`, la completa).

> El kit [`agentic-second-brain`](https://github.com/brunogiel/agentic-second-brain) trae además un `/brain-decide` local, aparte de este repo: no necesita ni Claude ni Supabase, y es una tercera cosa.

### Instalar la versión fácil

1. **Cloná el repo e instalá** (es lo único que se hace en la terminal):

   ```bash
   git clone https://github.com/brunogiel/botonera.git && cd botonera
   ./install.sh --facil --agente claude
   ```

   Copia el skill a `~/.claude/skills/botonera`. No pide dirección ni claves, no crea cuentas y no escribe nada fuera de esa carpeta.

2. **En Claude, escribí `/botonera` y pedile que publique tu página.** Es privada: solo la ves vos, con tu cuenta de Claude.

3. **Abrí el link que te da**, en el celu o en la compu, y guardalo en favoritos. Cada vez que Claude tenga algo para que decidas, aparece ahí como tarjetas.

Qué **no** tiene la fácil: no manda avisos al celu (si no abrís la página, nadie te avisa), no tiene ícono propio en el celu, funciona solo con Claude y no tiene PIN: entra quien tenga tu cuenta de Claude. Tus datos viven en tu cuenta de Claude, no en tu compu ni en un servidor tuyo. **Cuánto cuesta:** pide un plan de Claude que permita publicar páginas. Para borrarla, pedile a Claude que borre tu página (o borrala desde la galería de páginas de claude.ai) y borrá `~/.config/botonera/facil-url`.

### Instalar la versión completa

Está más abajo, en [Instalación](#instalación-versión-completa). Usa la terminal (la ventana de comandos) y dos cuentas gratis: **Supabase** guarda las tarjetas y **Vercel** (o cualquier hosting estático) le da una dirección web a tu botonera.

Glosario de una línea: la **clave pública** (en Supabase aparece como *publishable* o *anon*) es la
llave que identifica tu proyecto y viaja en la web; sola no lee nada. El **secreto** es otra cosa: se
genera en tu máquina y nunca sale de ahí.

## Qué trae cada tarjeta

- **Qué se decide** y el dato que lo decide, en dos líneas.
- **El agente recomienda** y por qué. El botón recomendado va siempre a la derecha, bordeado, sin marcar.
- **Botones que dicen la acción** («Cerrá el PR» / «Dejalo abierto»), o varias opciones cuando no es un sí o no.
- **«Editar»** para decir que sí con un cambio: los valores que propuso el agente salen cargados en campos
  (texto, texto largo, número, fecha u opción). Un comentario libre en cada tarjeta.
- **«+info»** para pedir que se explique mejor, sin decidir: elegís cómo (más contexto, dibujo corto, dibujo
  largo, escribirlo distinto, otro ejemplo) y el agente reescribe la tarjeta.
- **«Esto es regla»** en el detalle: el agente anota la decisión como regla permanente.
- **«Después»** para no decidir ahora; el agente no aplica nada y lo deja anotado.
- **Si no decidís**, qué pasó hasta acá y, plegado, el impacto de cada lado. Un **detalle** plegado para lo que no entra en el contexto.
- **Tarjetas críticas**: las que mueven plata, no tienen vuelta atrás o cambian algo de fondo llevan borde rojo y una franja con
  un fuego y el motivo, para que frenes ahí ([captura](docs/card-critica.png)).
- **Tarjetas de revisión** («mirá esto que hice»), con un solo botón: Revisado.
- **«Ya no aplica»** en una tarjeta que el agente reemplazó por otra.
- **Snooze** para dejar una botonera entera para más tarde (hasta 8 días). Duerme sin avisos y vuelve sola arriba con tus marcas.
- **Para la compu**: desde el celu, «En la compu» deja una botonera guardada para cuando estés en la pantalla grande. En la compu vuelve a su categoría con una laptop chica. Las que vuelven del snooze llevan un reloj.
- **Patear**: en «¿Cuándo vuelve?», «Patear» deja una botonera en Snoozeadas sin fecha, hasta que la despiertes. En la lista dice «sin fecha» y va al final.

La web tiene tres pestañas abajo, una vista por vez: **Sesiones** (qué hace cada sesión del agente y lo
que ya terminó hoy), **Decisiones** (las botoneras) y **Bloqueos** (lo que solo vos podés hacer y lo que
murió con error).

## Reuniones: de Granola a tarjetas

Si grabás tus reuniones con Granola, [`reuniones/`](reuniones/README.md) las convierte en una tanda de tarjetas por reunión: tareas con dueño y plazo, decisiones sin cerrar y preguntas a terceros, cada una con su cita. Un detector (launchd) baja el transcript, una conversación de Claude Code lo procesa y la botonera te espera la respuesta. Los mails quedan como borrador dentro de la card y no salen sin tu clic. Hoy exige una conversación de Claude Code abierta escuchando. Necesita macOS, Granola de escritorio y la botonera completa. Guía, instalación y privacidad en [`reuniones/README.md`](reuniones/README.md).

## Cómo funciona

```
tu agente  ──armar.py──▶ Supabase (tu proyecto) ◀─entrás─ tu web en el celu
     ▲                        │                          (swipe, Enviar)
     └──── esperar.py ◀───────┘  la respuesta vuelve a la sesión
```

- `armar.py` valida el JSON de la tanda, arma la página y la publica. Si el servidor la rechaza o no hay red, sale con error.
- `esperar.py` espera en segundo plano y sale cuando decidiste. Con `--una-vez` consulta una sola vez, para agentes que no pueden esperar.
- `marcar.py` cierra el circuito; la web muestra qué se aplicó y qué no.
- `retomar.py` aplica una decisión aunque la sesión que preguntó ya no esté viva.
- `vuelo.py` cuenta qué hace la sesión; `obstaculo.py` publica lo que solo la persona puede hacer.
- La web no ejecuta nada. Ejecuta siempre la sesión de tu agente.

## Con qué agente se usa

| Agente | Se instala con | Dónde queda el skill | Cómo se invoca |
|---|---|---|---|
| Claude Code | `./install.sh --agente claude` (es el default; con `--facil`, la versión fácil)  | `~/.claude/skills/botonera` | `/botonera` |
| Cursor | `./install.sh --agente cursor` | `~/.claude/skills/botonera` | `/botonera` |
| Codex | `./install.sh --agente codex` | `~/.agents/skills/botonera` | `$botonera` |
| Otro agente | `./install.sh --agente otro --skill-dir <carpeta>` | la carpeta donde tu agente lea sus instrucciones | pedile que siga el `SKILL.md` |
| Bot en un servidor | `./install.sh --solo-skill --skill-dir <carpeta>` | la que quieras | ver la receta de abajo |

El instalador reescribe la ruta del skill dentro del `SKILL.md` y de `rot.md` que instala, así que un
agente que no es Claude Code no ve rutas ajenas. Si tu agente no puede dejar un proceso corriendo mientras
vos decidís, el `SKILL.md` trae el flujo alternativo: publica, te dice la clave, vos escribís «listo» y
recién ahí consulta con `esperar.py <clave> --una-vez`.

Solo de Claude Code: el link «Abrir la conversación» de la web y el hook `entregar.py`.

**Receta para un bot en un servidor** (un agente sin tu secreto completo):

1. En tu máquina, con la instalación completa hecha: `python3 <skill>/secret-bot.py`. Escribe `env-bot` e imprime un SQL; ejecutalo en Supabase.
2. Llevá `env-bot` al servidor, a un archivo con permisos 600, fuera de cualquier repo.
3. En el bot: `export BM_ENV_FILE=<ruta de ese archivo>` (o las tres variables `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `BM_SECRET`).
4. Cada sesión: `export BM_SESSION_ID=bot-<nombre>`. Sus claves empiezan con `bot-`.
5. Opcional, para achicar imágenes: `pip install pillow`.
6. Que el bot siga el `SKILL.md` instalado (`./install.sh --solo-skill` copia solo el skill: no genera secreto ni SQL).

El secreto de bot solo sirve para claves `bot-…`: no ve el resto de las tandas, ni el PIN, ni publica errores.
Para darlo de baja: `delete from public.bm_config where k = 'bot_secret_sha256';`.

## Instalación (versión completa)

Necesitás: Python 3.9+, `curl`, una cuenta gratis de [Supabase](https://supabase.com), un hosting estático
(abajo, [Vercel](https://vercel.com)) y el [CLI de Supabase](https://supabase.com/docs/guides/cli) para la
función de avisos. El instalador te avisa (sin cortar) si te falta el CLI de Supabase o el de Vercel y te
dice cómo instalarlos.

1. **Creá un proyecto en Supabase.** En *Project Settings → API* copiá la URL del proyecto (empieza con `https://`) y la
   clave pública (*publishable* o *anon*).

2. **Cloná y corré el instalador:**

   ```bash
   git clone https://github.com/brunogiel/botonera.git && cd botonera
   ./install.sh --agente claude --url https://TU-PROYECTO.supabase.co --key TU_CLAVE_PUBLICA
   ```

   Prueba que la URL y la clave respondan (si no, te manda a *Project Settings → API*; `--sin-probar` saltea
   la prueba), copia el skill, guarda tu config en `~/.config/botonera/env` (permisos 600, con un secreto que se
   genera ahí y nunca se imprime), escribe `web/config.js` y deja `~/.config/botonera/instalar.sql`. Al final
   imprime la ruta completa del SQL y el comando para copiarlo al portapapeles.

   La primera vez te pregunta **cómo querés entrar**. Para no responder la pregunta, pasale `--acceso`:

   | `--acceso` | Con qué entrás | Para quién |
   |---|---|---|
   | `pin` (default) | Un PIN de 4 dígitos | La más rápida. Es una puerta de comodidad |
   | `usuario` | Usuario y contraseña | Más firme, y tu gestor de contraseñas la completa solo |
   | `supabase` | Mail y contraseña de una cuenta de tu proyecto de Supabase, más un código de 6 dígitos de una app | La más segura: con la contraseña sola no se entra. Gratis, con unos minutos más en el panel |

   Se puede cambiar después. El detalle está en [Seguridad](#seguridad).

3. **Pegá `instalar.sql`** en el *SQL Editor* de Supabase y ejecutalo. Crea las tablas, las funciones y los cron de avisos, y registra el hash de tu secreto.

4. **Subí la función de avisos** (desde la carpeta `botonera`):

   ```bash
   supabase login
   supabase functions deploy bm-avisar --project-ref TU-PROYECTO --no-verify-jwt
   ```

5. **Subí la web.** Cualquier hosting estático sirve si respeta los headers de `web/vercel.json`. Con Vercel:

   ```bash
   cd web && vercel deploy --prod
   ```

   Vercel te va a preguntar si querés crear el proyecto nuevo, cómo llamarlo y en qué carpeta está el código (la actual, `web`). No hace falta configurar nada más: la web es estática.

6. **Poné con qué entrás**, según lo que elegiste. Te lo pide por teclado; no se pasa por argumento.

   ```bash
   python3 ~/.claude/skills/botonera/pin.py poner      # PIN de 4 dígitos
   python3 ~/.claude/skills/botonera/pin.py usuario    # usuario y contraseña de 12 caracteres o más
   python3 ~/.claude/skills/botonera/pin.py supabase   # cuenta de Supabase y código: te pide solo el mail
   ```

   Para `supabase`, antes hacé esto en el panel de Supabase, en **Authentication**: apagá *Allow new users to sign up* (en
   *Sign In / Providers*) y después creá tu usuario (en *Users*) con tu mail, una contraseña larga y *Auto Confirm User*
   marcado. Corré `pin.py supabase` y entrá a la web enseguida (hasta que sumás el código, quien tenga la contraseña de la cuenta puede sumar el suyo): la primera vez te muestra un QR para sumar la botonera a tu
   app de códigos (1Password, Contraseñas del iPhone, Google Authenticator u otra).

7. **En el celu**, abrí la URL de tu web, entrá, agregala a la pantalla de inicio y tocá **Activar avisos**. En iPhone los avisos funcionan solo con la web agregada a la pantalla de inicio.

8. **En tu agente**, invocá `/botonera` (`$botonera` en Codex).

Podés repetir el instalador cuando quieras: reusa tu secreto y las migraciones se pueden repetir. Si venís de la 1.2.x, volvé a correrlo, pegá el `instalar.sql` nuevo y redesplegá la web.

### Opcional: red de seguridad (Claude Code)

Si la sesión se reinicia mientras esperaba, la respuesta queda guardada en la base. `entregar.py` la entrega igual como hook de Claude Code:

```bash
./install.sh --hook   # imprime el bloque para el archivo de ajustes de Claude Code
```

## Uso

- **`/botonera`**: las decisiones abiertas de esta conversación. **`/botonera <tema>`**: las de ese tema.
- Las categorías del home se editan en `categorias.json`, dentro de la carpeta del skill. El orden de la lista es el orden del home. `privada: true` hace que los avisos no nombren esa categoría.

Mantenimiento (reemplazá la ruta por la de tu agente si no es Claude Code):

```bash
python3 ~/.claude/skills/botonera/pendientes.py        # decidido y sin aplicar, y obstáculos resueltos
python3 ~/.claude/skills/botonera/colgadas.py          # tandas que no cerraron
python3 ~/.claude/skills/botonera/retomar.py <clave>   # el brief para aplicar una decisión sin la sesión viva
python3 ~/.claude/skills/botonera/pin.py estado        # cómo se entra, bloqueo, sesiones y avisos
```

### Lo que solo vos podés hacer: obstáculos

Si el agente se frena por algo que solo vos podés hacer, lo publica en la pestaña **Bloqueos**, en «Te esperan a vos», con qué hacer y qué frena:

```bash
python3 ~/.claude/skills/botonera/obstaculo.py --titulo "Iniciá sesión en el panel" --link https://ejemplo.com \
    --frena "el reporte semanal" --por-que "pide un login tuyo" --retoma "corro el reporte" --de "reportes"
```

Cuando tocás «Listo», `pendientes.py` lo muestra como resuelto y la sesión retoma lo frenado.

Bloqueos muestra cada obstáculo en una fila cerrada (título y qué frena), agrupada por categoría como Decidir; un toque abre el detalle y los botones. La categoría sale de `--de` o de `--categoria <id>` (un id de `categorias.json`); sin ninguna va a «Otras».

### Fila «Con error»

Lo que murió sin avisar aparece en Bloqueos hasta que tocás **Visto**. Se publica con `errores.py` (`errores.py publicar '{"tipo":"tarea","origen_id":"mi-tarea","titulo":"Reporte","motivo":"Límite de uso"}'`).

## Seguridad

**El PIN es una puerta de comodidad, no un control fuerte.** Son 4 dígitos y la base guarda su hash, que con
tan pocas combinaciones se puede revertir si alguien lee tu base. Y quien entra con el PIN no solo ve
tarjetas: lo que escribe en un comentario o en un campo llega a tu agente como texto, y el agente puede ejecutar
una orden clara. El `SKILL.md` le pide confirmar en la conversación cualquier orden que borre, pague, mande algo
a un tercero o toque credenciales, pero la protección real es que nadie más tenga tu PIN.

**Las otras dos formas de entrar.** Vale **una sola a la vez** y lo hace cumplir la base, no la pantalla: al poner una se
borran las otras y se cierran las sesiones abiertas.

- **Usuario y contraseña** (`usuario`). La contraseña lleva 12 caracteres o más y se guarda con bcrypt en tu base. Tiene el
  mismo bloqueo que el PIN, y solo cuentan los fallos con el usuario correcto, así que elegí un usuario no obvio: el bloqueo
  revela cuál es. Si la olvidás, poné otra con `pin.py usuario` desde tu máquina.
- **Cuenta de Supabase y código** (`supabase`). La contraseña y el código los maneja Supabase Auth. La base deja pasar solo a
  tu cuenta y solo después del código: otra cuenta del mismo proyecto no entra. El código lo genera una app en tu celu; nadie
  te lo manda y no cuesta nada (por SMS, Supabase lo cobra aparte). Los límites de intentos son los de
  [Supabase Auth](https://supabase.com/docs/guides/auth/rate-limits). **Si perdiste el teléfono**, corré `pin.py supabase` de
  nuevo: borra el código viejo y la web te deja sumar otra app. **Si olvidaste la contraseña**, borrá el usuario en el panel,
  crealo otra vez y corré `pin.py supabase`.

Para cambiar de una a otra, primero la credencial y después la web. Si `pin.py` falla, no cambió nada y la web de antes
sigue entrando:

1. `./install.sh --acceso <pin|usuario|supabase>`, y pegá el `instalar.sql` nuevo si venís de una versión anterior a la 1.5.0.
   Todavía no subas la web.
2. Corré el `pin.py` que corresponde (paso 6 de la [instalación](#instalación-versión-completa)). Anota la forma nueva en
   `~/.config/botonera/env`, así un `./install.sh` sin flag no vuelve a la pantalla de antes.
3. Volvé a subir la web enseguida: entre el paso 2 y este, la web de antes no deja entrar a nadie.

Con `supabase`, entrá a la web apenas la subas y sumá tu app de códigos. Hasta ese primer alta, la cuenta entra solo con la
contraseña, y quien la tenga puede dar de alta su propio código.

Lo que no cambia con ninguna: quien entra puede darle órdenes a tu agente, y la sesión del celu dura 30 días. El código se
pide al entrar, no en cada decisión. Es una botonera para una sola persona, no un sistema de cuentas.

**Qué ve cada llave:**

| Llave | Dónde vive | Qué puede |
|---|---|---|
| Clave pública | en la web (`config.js`) | nada por sí sola: solo intentar entrar |
| PIN, contraseña o código / sesión de la web | tu cabeza o tu celu / el navegador del celu (vence a los 30 días) | ver tus tarjetas, decidir, snoozear |
| Secreto total | `~/.config/botonera/env` (600), en la base solo su hash | publicar, leer respuestas, poner con qué se entra, desbloquear |
| Secreto de bot | `env-bot` (600) | solo claves y sesiones `bot-…` |

La URL de tu web no es un secreto. Las tablas tienen RLS prendido y ninguna política: no se leen con la clave pública.

**Bloqueo del PIN.** Tras 10 fallos seguidos la entrada se bloquea 15 minutos. Cada tanda nueva de 10 fallos
duplica la espera (15, 30, 60 minutos… hasta un tope de 24 horas) y un ingreso correcto la pone en cero.
`pin.py desbloquear` la levanta ya, y `pin.py estado` dice si está bloqueada. Como la clave pública es visible,
cualquiera podría gastar tus intentos: por eso el bloqueo es temporal y no queda afuera hasta que vuelvas.
Con usuario y contraseña el bloqueo es el mismo, pero solo cuentan los fallos con tu usuario: quien no lo sabe no puede bloquearte.

**Qué se manda a terceros:** a **Supabase**, todo el contenido de tus tarjetas y respuestas; a tu **hosting**
(Vercel), la web estática; a **jsdelivr** y **Google Fonts**, el pedido de código y tipografías cuando abrís la
web (ven tu IP); a Apple o Google, el **aviso push** (cifrado, con el título de la botonera salvo en las
categorías `privada`). Tus secretos no van a ninguno.

**Rotar el secreto:** borrá `~/.config/botonera/env`, corré `./install.sh` de nuevo (genera uno nuevo) y pegá el
`instalar.sql` nuevo en Supabase. **Cerrar todas las sesiones:** `pin.py poner` con un PIN nuevo, o `pin.py usuario` o `supabase`, según cómo entres. Nunca copies
`env` ni `env-bot` a un repo, un chat o un log.

**Cuánto cuesta.** Al momento de escribir esto, Supabase y Vercel tienen planes gratis que alcanzan para uso
personal; los límites cambian, mirá [Supabase](https://supabase.com/pricing) y [Vercel](https://vercel.com/pricing).
El gasto de tu agente (tokens) es aparte.

**Entrar holgado en el plan Free de Supabase.** Desde la 1.4.0 la botonera cuida la salida de datos (5 GB por mes en Free): el agente consulta una lista liviana de pendientes, sin el html ni las imágenes de cada tanda, y una poda diaria saca las imágenes de las tandas cerradas hace más de 7 días.

### Poda diaria

La migración `20261203000000_bm_egress_liviano.sql` deja la función `bm_podar_imagenes(p_dias)` y la programa con pg_cron (el mismo que ya usan los avisos, y que viene en el plan Free) todos los días a las 07:15 UTC: poda lo cerrado hace más de 7 días y limpia el historial del cron. Para podar a mano, o con otro plazo, corré `select public.bm_podar_imagenes(7);` en el SQL Editor de Supabase. Podar saca solo el base64 de las imágenes; el texto, las respuestas y las marcas quedan.

## Qué no trae

Esta versión no incluye: crear una tarea nueva desde el celu, dictado, inbox, ni lecturas. Sí conserva la fila
«Con error». Los avisos «Tarea hecha» tampoco.

## Probar en local

Con Docker y el CLI de Supabase, y los puertos 54321 en adelante libres:

```bash
supabase start                       # aplica las migraciones solas
python3 tests/prueba_local.py        # publica, entra (de las tres formas), decide, recibe, marca y retoma
bash tests/prueba_instalador.sh      # el instalador y los scripts de config, sin red y con un HOME temporal
python3 -B tests/prueba_critica.py   # el campo `critica` de armar.py, sin red ni Docker
```

La web tiene sus propias pruebas, sin Supabase (Playwright, de a un archivo por vez): `cd tests && npm install && npx playwright install chromium`, y después `npm run e2e:todo` (o uno solo: `npm run e2e:simple`, `e2e:card`, `e2e:snooze`…).

La versión fácil tiene las suyas, con un `window.claude` falso: `node facil/tests/e2e.js` y `node facil/tests/mismo-diseno.js` (que compara la web real con la página fácil, con los mismos datos). Después de tocar `web/index.html`, regenerá la página con `python3 facil/derivar.py`; `python3 facil/derivar.py --check` dice si está al día.

## Desinstalar

1. Borrá la carpeta del skill (`~/.claude/skills/botonera`, `~/.agents/skills/botonera` o la que hayas elegido).
2. Borrá `~/.config/botonera/` (tu secreto, la config y los SQL).
3. Borrá el proyecto de Vercel y, si querés, el proyecto de Supabase (ahí viven tus tarjetas).
4. Quitá de los ajustes de tu agente el hook de `entregar.py`, si lo sumaste.

Para pausarla sin desinstalar: borrá `~/.config/botonera/env`. `armar.py` sigue armando el html local y avisa que no publicó.

## Licencia

MIT.
