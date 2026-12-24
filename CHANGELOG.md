# Changelog

## Sin publicar

**Bloqueos deja de repetir tarjetas y de mostrar las ya resueltas.**

- Publicar con el mismo comando que una tarjeta abierta ya no crea otra, aunque cambie el título.
- `obstaculo.py --abiertos` lista lo que sigue abierto y `--resuelto <id>` cierra una tarjeta que ya se hizo sin tocar «Listo».
- **Hay que aplicar la migración `20261224000000_bm_obstaculos_cerrar.sql` y volver a instalar el skill.**

## Sin publicar

**Sesiones deja de decir «Trabajando» cuando no hay nadie trabajando.**

- Lo que necesita que lo revises aparece en **«Bloqueadas»** con la pastilla «Bloqueado» (antes «Te espera», mezclado con lo que corría).
- Una fila anotada sin novedades hace más de 2 horas pasa a **«Sin novedad»**.
- `vuelo.py hook` marca sola como bloqueada la fila de una sesión que terminó su turno (hay que agregar el hook en Claude Code).

## Sin publicar

**Sesiones usa el mismo título que la app de Claude.**

- Cada fila de una conversación de Claude Code se llama como en la app, para poder encontrarla (antes: carpeta y branch, o el título de la tanda). En las filas de una tanda, el título de la tanda pasa al detalle.
- `vuelo.py` y `armar.py` leen ese título de los datos locales de la app; si no está (otro agente), queda lo de antes. **Hay que volver a instalar el skill.**

**Limpieza: se saca de la web el código de las pantallas Hoy y Resultados, que ya no existen.**

- Se borran 14 funciones sin uso (Hoy, «Lo urgente», borradores, la lista de Tareas y la salud de Vada), el buscador de resultados y 61 reglas de CSS que solo esas pantallas usaban. La web deja de consultar `bm_hoy` en cada actualización (una llamada por minuto para una pantalla que no está).
- No cambia nada de lo que se ve: Sesiones, Decidir y Bloqueos quedan igual, y el lector de informes («Ver el informe») sigue andando.
- **Pruebas:** pasan las 12 suites e2e y `check-css.py`.

**Sesiones guarda el informe de las tareas del bot que ya terminaron.**

- Una tarea que Vada pidió por WhatsApp y terminó hoy aparece en **«Hechas hoy»** como Hecha. Al abrir la fila hay un botón **«Ver el informe»**, que abre el lector con el informe completo y el link para seguir en Claude. Pasadas 24 horas va al archivo, también con su informe.
- Mientras corre ya se veía en «Trabajando ahora» (vuelo del bot, #19); ahora queda a la vista cuando termina.
- **El informe nunca pasa por Decidir:** una migración nueva (`20261222000000_bm_informe_nace_archivado.sql`) agrega un disparador que deja archivado, al crearlo, el resultado de una tarea de WhatsApp (`bot-tarea-t<N>-r<M>`) que solo trae una card de revisión y no empieza con «Pregunta:». Un resultado que pregunta, o que trae una decisión, nace abierto. Repetible; no cambia filas existentes.
- **Pruebas:** `e2e-informe.js` (la fila de hoy y la vieja, el botón, el lector y volver).

**El bot (Vada) anota sus tareas en curso en Sesiones, y se ve quién hace qué.**

- **`20261221000000_bm_vuelo_bot.sql`:** el secret de bot puede anotar y cerrar vuelos, solo los que tienen `session_id` con prefijo `bot-` (como ya hacía con sus claves y sus obstáculos). No toca los de las sesiones de Claude Code. Se puede correr más de una vez; no cambia ninguna fila.
- **Sesiones pinta cada fila según quién la hace:** un punto verde azulado para Vada (claves y sesiones `bot-`) y uno terracota para una sesión de Claude. Cuando conviven las dos aparece una leyenda arriba.
- **Pruebas:** `prueba_local.py` ahora espera que el bot anote un vuelo `bot-` y que se le rechace uno ajeno (antes esperaba que no pudiera anotar ninguno).

**Categorías más genéricas: Trabajo · Emprending · DJ · Estudio · Casa · Sistema · Otras.**

- **Casa** junta Plata, Salud y Familia (y Mudanza), y es privada: el aviso al celu no muestra su nombre. **Clientes** pasa a Trabajo. **Música** pasa a **DJ**. Nuevas: **Emprending** (Hola Menu, negocio) y **Estudio**.
- Lo que llega con un id viejo (`plata`, `clientes`, `musica`…) o con un proyecto como «Hola Menu», «Mudanza» o «Vada» cae solo en la categoría nueva por alias. Las botoneras ya publicadas conservan la categoría con que se armaron.

**La interfaz vuelve a ser la de Bruno: Sesiones · Decidir · Bloqueos.**

- **Tres pestañas como las de Bruno.** Sesiones a la izquierda («Trabajando ahora», «Hechas hoy» y el archivo), Decidir en el centro y Bloqueos a la derecha, con su pantalla propia. Sin la fecha, el clima, la agenda, «Lo urgente», «Decidir ahora», los borradores ni los mails sin contestar en Decidir.
- **Se sacan de la pantalla** las pestañas Tareas y Hoy, la lista de Resultados con su lector y la salud de Vada. Lo que hacen las tareas de Vada sigue llegando como botoneras (categoría «tareas») y se decide desde Decidir. El código y las migraciones (`bm_hoy`, etc.) quedan, solo que la web ya no los muestra.
- `?tab=hoy`, `?tab=tareas` y `?tab=resultados` abren Decidir; `?tab=sesiones` abre Sesiones; `?tab=bloqueos` y `?tab=vada`, Bloqueos.
- **Pruebas:** vuelven `e2e-sesiones.js` y `e2e-simple.js` de Bruno; se sacan `e2e-hoy.js` y `e2e-resultados.js`, que probaban pantallas que ya no están.

**Pestañas: «Trabajando ahora» a la izquierda y Bloqueos como pantalla propia.**

- **Tareas (izquierda)** abre con «Trabajando ahora»: las sesiones de Claude en curso o en vuelo (lo que cada una anota con `vuelo.py`) y el archivo, antes de lo de Vada y los Resultados.
- **Bloqueos (derecha)**, antes «Vada», queda solo con lo que te espera (obstáculos, sesiones trabadas, errores) y la salud de Vada y del cerebro. Las sesiones ya no van debajo.
- `?tab=sesiones` abre Tareas; `?tab=vada` y `?tab=bloqueos` abren Bloqueos.

**Pestaña «Hoy»: la botonera abre en el día y el estado de las tareas.**

- **Pestaña `Hoy`, la primera.** Abre ahí salvo que el link pida otra cosa (`?c=<clave>` abre Decidir; `?tab=<hoy|sesiones|decisiones|bloqueos>` abre esa). Muestra la mañana (fecha, clima, agenda, cumpleaños, mail sin contestar), los conteos de Decidir y Bloqueos (de lo que la web ya lee), las tareas por estado y la salud del bot. Con el documento de más de 15 minutos dice que el bot puede estar caído y no lo presenta como actual.
- **`bm_hoy`** (migración `20261217000000_bm_hoy.sql`): una fila con un documento JSON. `bm_hoy_publicar(p_secret, p_datos)` lo reescribe (secret total o de bot; pide `v` numérico y menos de 64 KB) y `bm_hoy(p_token)` lo lee la web. Sin la migración la pestaña dice «sin datos» y sigue con los conteos.
- Una versión del documento que la web no conoce (`v` distinto de 1) se trata como «sin datos».
- **Pruebas:** `tests/e2e-hoy.js`. Las demás pruebas que miran el mazo fijan la pestaña inicial con `window.__tabInicial`.
- **Hoy se lee también en modo oscuro.** El home es crema con tinta oscura en los dos modos; Hoy usa esa paleta fija en vez de las variables del tema.
- **«Lo urgente»** debajo de la fecha y el clima: hasta 5 cosas en este orden (tarea que espera tu respuesta, evento en las próximas 3 h, decisiones que vencen hoy, Bloqueos, borradores listos, mail sin contestar), cada una con el punto del color de su categoría y un toque para ir. Sin nada, dice «Nada urgente».
- **«Borradores listos»**: lista del documento (`borradores: [{asunto, para, link, desde, cat}]`; sigue `v` = 1, un documento sin el campo anda igual). Solo se pinta un link https y un color que sea `#rrggbb`.
- **Categoría `musica`** en `skill/categorias.json`.
- **`bm_retirar(p_secret, p_clave)`** (migración `20261219000000_bm_retirar.sql`): archiva una tanda abierta cuyas cards son todas `revision`, en un solo UPDATE; si ya la contestaron devuelve el estado y no toca nada. El secret de bot solo sobre claves `bot-`.

## 1.7.0 · 2026-12-21

**Guardar una botonera para la compu.**

- **«En la compu» en «¿Cuándo vuelve?».** Desde el celu, en la card negra de una botonera, la primera opción del sheet la deja guardada para cuando estés frente a la pantalla grande. Después vienen las horas de siempre, bajo «O a una hora». En la compu el sheet queda como antes.
- **En el celu**, la guardada duerme en «Snoozeadas», va primero y lleva una laptop. El encabezado cuenta cuántas hay y dice cuándo vuelve la próxima de las otras. «Verla acá» abre su mazo sin cambiar nada en la base; si salís sin enviar, vuelve a Snoozeadas. Al guardar sale un aviso con «Deshacer».
- **En la compu** no duerme: vuelve a su categoría como un snooze que despertó, ordenada por cuándo la guardaste. La fila de la categoría dice «N para la compu» con una laptop chica, y en la lista de la categoría la botonera lleva la misma marca. La card negra lleva el chip «Guardada para la compu · hace N». Las dos pantallas se distinguen por ancho de ventana (860 px o más) y puntero fino, y se reevalúan si cambia el tamaño de la ventana.
- **Las que vuelven del snooze también se notan.** Su categoría dice «N volvió del snooze» con un reloj, la botonera lleva la marca en la lista y la card negra trae el chip «Volvió del snooze · hace N», hasta que se envía. Pasa en el celu y en la compu.
- **Despertar, snoozear a una hora o enviar** sacan la marca de «para la compu». Una botonera enviada deja de aparecer en Snoozeadas al instante, sin esperar a la próxima lectura.
- **`esperar.py`** imprime una vez `maestro: <clave> guardada para la compu` y sale 0, como con el snooze: la sesión relanza la misma espera, sin `marcar.py`. `SKILL.md` lo suma a las salidas posibles.
- **Una migración nueva** (`20261220000000_bm_para_compu.sql`): la columna `para_compu_at`, `bm_para_compu` (guarda con un snooze de 100 años, así los avisos, los vencimientos y «colgadas» la tratan como dormida sin tocar nada más) y los cambios en `bm_lista`, `bm_snoozear`, `bm_despertar`, `bm_decidir_pin`, `bm_recibir` y `bm_pendientes`. `install.sh` la suma sola y se puede repetir. No cambia ninguna fila existente.
- **Pruebas:** `tests/e2e-para-la-compu.js` (21 casos: el sheet en celu y en compu, guardar y Deshacer, Snoozeadas, «Verla acá», las marcas y el chip en la compu, la marca de las que vuelven del snooze, enviar y el corte de ancho). El arnés suma el escenario `compu` y la RPC `bm_para_compu`.

## 1.6.0 · 2026-12-16

**Reuniones: de una reunión de Granola a tarjetas en la botonera.**

- **Carpeta nueva `reuniones/`** (el skill de la botonera, `skill/`, no cambia). Un detector con launchd baja las reuniones nuevas de Granola, una conversación de Claude Code abierta («Reuniones») las procesa y publica **una tanda por reunión**; la respuesta vuelve con `esperar.py` y se aplica solo lo que marcaste. Guía completa en `reuniones/README.md`.
- **Detector** (`watcher/granola_watch.py`, solo biblioteca estándar, más `granola_mcp.py` para el MCP de Granola). Filtra las reuniones privadas por título **antes** de bajar nada (sin lista de privados no procesa nada), espera a que el transcript quede estable, deja cada reunión en una cola local y la entrega de a una. Con el launchd `com.botonera.granola-cola` encola cada 2 minutos aunque la conversación esté cerrada; si una reunión espera 3 minutos sin nadie escuchando, avisa con un obstáculo en Bloqueos y una notificación de la Mac. La primera pasada solo siembra.
- **Skill `procesar-reunion`.** Ledger (nunca reprocesa sin avisar), extracción con subagente en 4 baldes con cita y minuto y chequeo de cobertura, triage con la invariante `cards + fyi + descartados = ítems`, una card por tarea solo con dueño y plazo, borrador del mail dentro de la card (nunca se manda solo; «Mandalo ahora» es el clic), botones con actor (CLAUDE y el nombre que configures), siempre hay tanda, y las reglas de «lo que alguien dice que va a hacer no es un hecho», mirar los adjuntos de Granola y no inventar cifras.
- **Bitácora y hook de compactación** (`sesion/`): una sesión larga retoma el hilo con su rol y lo que quedó a medio camino.
- **Instalador** `reuniones/instalar.sh`: copia el skill y el detector, deja un `rutas.json` de ejemplo (datos inventados), carga el launchd cuando ya hiciste el login de Granola y editaste tu `rutas.json` (con el de ejemplo no lo carga) y no toca nada más. Con `--desinstalar` lo saca (`--purgar-datos` borra también tu token, ledger y transcripts). `reuniones/prueba.sh` hace chequeos en seco, sin Granola ni red.
- **Limitación:** hace falta una conversación abierta escuchando (ver el README de reuniones).
- **Seguridad:** el título de la reunión nunca va en un comando de shell (el ledger y la bitácora leen el título del archivo del detector con `--id`), los ids se validan, token, transcripts, extracciones, cola, logs y ledger van con permisos 600, el filtro de privadas se repite antes de bajar el transcript, y el launchd no arranca mientras `rutas.json` sea el de ejemplo.

## 1.5.0 · 2026-12-16

**Tres formas de entrar a la web: PIN, usuario y contraseña, o cuenta de Supabase con código.**

- **Se elige al instalar.** En una instalación nueva, `install.sh` pregunta. `--acceso pin|usuario|supabase` contesta sin preguntar, y sin terminal o con `--yes` queda el PIN. Al actualizar se acuerda de lo elegido (`BM_ACCESO` en `~/.config/botonera/env`), y `pin.py` lo anota ahí cuando cambiás de forma, así un `install.sh` sin flag no vuelve a la pantalla de antes. Quien ya usa el PIN no tiene que hacer nada.
- **Usuario y contraseña** (`pin.py usuario`). 12 caracteres o más, guardada con bcrypt. La respuesta no dice si falló el usuario o la contraseña. El bloqueo es el mismo del PIN, pero cuentan solo los fallos con el usuario correcto: quien no lo sabe no te puede dejar afuera.
- **Cuenta de Supabase y código** (`pin.py supabase`). Mail y contraseña de Supabase Auth más un código de una app (TOTP), que es gratis. La primera vez la web muestra el QR. Con la contraseña sola no se entra, y otra cuenta del proyecto tampoco. Correr `pin.py supabase` de nuevo borra el código viejo, por si perdiste el teléfono.
- **Vale una sola a la vez y lo hace cumplir la base.** Poner una borra las otras. Con la clave pública a la vista, esconder la pantalla del PIN no alcanza: alguien podría seguir probando PIN contra `bm_entrar`.
- `pin.py estado` suma `acceso=pin|usuario|supabase`, y `pin.py desbloquear` sirve para PIN y usuario. La versión fácil y la demo no cambian.
- Una migración nueva (`20261216000000_bm_acceso.sql`): `bm_poner_usuario`, `bm_entrar_usuario`, `bm_poner_supabase`, `bm_entrar_supabase` y `bm_acceso_limpiar`, y los cambios en `bm_poner_pin` y `bm_estado_pin`. `bm_entrar` queda igual. `install.sh` la suma a `instalar.sql` y se puede repetir.
- **Arregla un agujero del bloqueo del PIN que ya existía.** `bm_entrar` dormía medio segundo tras sumar el fallo. Con la fila `pin_fallos` ocupada por otro intento, esa espera pasaba el límite de tiempo de la conexión, la transacción se deshacía y el fallo no contaba: se podía probar sin gastar intentos. Ahora `bm_entrar` (redefinido en la migración nueva) y `bm_entrar_usuario` no duermen; el bloqueo de 10 intentos es el único freno. Cambiar la credencial, además, corta los avisos del dispositivo de antes.
- **Pruebas:** «Usuario y contraseña» y «Cuenta de Supabase y código» en `prueba_local.py` (por eso `supabase/config.toml` prende TOTP), «Cómo se entra» en `prueba_instalador.sh` y los casos `usr-…`, `cta-…` y `alta-…` en `e2e-arranque.js`.

## 1.4.1 · 2026-12-09

**Una espera que no se cuelga, mazos con la derecha fija y la demo nueva en el README.**

- **`esperar.py` sale cuando la tanda está archivada.** Si la sesión que preguntó murió o alguien cerró la tanda, ya no sigue consultando hasta 8 días: imprime `maestro: <clave> archivada · <motivo>` (el `resumen_aplicado`, que lee con `bm_retomar`) y sale 0. Sin motivo, o si `bm_retomar` falla, imprime `maestro: <clave> archivada`.
- **`derecha_fija` en `armar.py`.** Con `"derecha_fija": true` en la raíz del JSON, una card sí/no puede traer `reco: "no va"` sin que el validador la rechace: sirve para mazos donde la persona ya fijó qué es la derecha (por ejemplo «Guardar» a la derecha y «Descartar» a la izquierda). El borde recomendado cae en el botón de la izquierda y los botones no se mueven. Sin la bandera, todo sigue igual.
- **Límite documentado:** una tanda admite hasta 3 MB de html (la base responde «html demasiado grande»). `SKILL.md` explica cómo achicar las imágenes de un mazo con muchas fotos.
- **GIF nuevo en el README** (`docs/botonera.gif`): muestra la botonera completa, con Decidir, Editar, +info, el resumen y el home.

## 1.4.0 · 2026-12-03

**Menos egress: la botonera entra holgada en el plan Free de Supabase.**

- **`bm_pendientes` liviano.** Antes devolvía cada tanda decidida y sin aplicar con su html y sus datos enteros (las imágenes en base64 incluidas, ~70 KB por fila), y `entregar.py` lo llama en cada prompt de las sesiones que publicaron. Ahora la fila trae `html` en null y `datos` solo con `items[{n, titulo, spec}]`: la misma forma, unas 70 veces menos peso por llamada (de ~211 KB a ~3 KB en una instancia real). Los lectores del skill usan solo `clave`, `session_id`, `sesion_titulo`, `estado`, `decided_at` y `respuesta_texto`, así que no cambian. El html y los datos enteros siguen en `bm_lista` y `bm_recibir`.
- **Poda de imágenes.** `bm_podar_imagenes(p_dias default 7)` saca el base64 de las imágenes de las tandas cerradas (aplicada, archivada o respondida en chat) hace más de `p_dias` días: en el html las cambia por un gif de 1x1 y en `datos.items[].imagen` saca el `src` y deja `"podada": true`. El texto, las respuestas y las marcas quedan.
- **Cron diario con pg_cron** (07:15 UTC): corre la poda con 7 días y limpia el historial del propio cron. pg_cron ya lo usan los avisos y viene en el plan Free.
- Una migración nueva (`20261203000000_bm_egress_liviano.sql`). `install.sh` la suma a `instalar.sql` y se puede repetir, así que actualizar desde la 1.3.x es volver a correr el instalador y pegar el SQL.
- **Pruebas:** `prueba_local.py` chequea que `bm_pendientes` no devuelva html ni imágenes y que `bm_podar_imagenes` saque el base64 solo de lo cerrado hace más de `p_dias`.

## 1.3.2 · 2026-11-27

**La demo en línea entra directo, sin pantalla de PIN.**

- La demo pública (`docs/demo/`) ya no pide PIN: abre en la botonera, con un cartel chico arriba a la derecha que dice «Demo con datos inventados». El botón «Salir» no está en la demo.
- La web que se instala (completa y fácil) no cambia: sigue con su PIN y su bloqueo temporal.

## 1.3.1 · 2026-11-27

**Bloqueos más corto de leer, un cartel para instalar la app y un ícono nuevo.**

- **Bloqueos compacto.** Arriba, un resumen («N para hacer», «N sesiones trabadas»). Cada obstáculo y cada sesión trabada es una fila cerrada con su título en dos líneas y una sola línea de «Frena …»; un toque abre el detalle (el porqué, el link o el comando con «Copiar», el estado y los botones Listo / No puedo / Comentar, o Archivar). Se abre una fila a la vez, y la que tiene el comentario abierto no se cierra sola.
- **Bloqueos agrupa por categoría, como Decidir.** Cada grupo lleva el ícono y el color de su categoría, en el mismo orden que Decidir; las sesiones trabadas van al final y lo que no trae categoría, en «Otras». `obstaculo.py` suma `--categoria <id>` (un id de `categorias.json`); sin él, la categoría sale de `--de`.
- **Cartel para instalar la app en el inicio del celu.** La primera vez que abrís la botonera desde el navegador del celu, un cartel explica cómo instalarla: en iPhone, «Compartir» y «Agregar a inicio»; en Android, el botón «Instalar» cuando el navegador lo ofrece. No sale en compu ni si ya corre instalada, y cerrarlo lo apaga para siempre.
- **Ícono nuevo:** el cuadrado entero es un mazo de cartas.
- **La demo en línea** muestra todo esto, con datos inventados.
- Una migración nueva (`20261127000000_bm_obstaculos_categoria.sql`): la columna `categoria` de los obstáculos, un parámetro opcional más en `bm_obstaculo_publicar` y la categoría en `bm_acciones_lista`. `install.sh` la suma a `instalar.sql` y se puede repetir, así que actualizar desde la 1.3.0 es volver a correr el instalador y pegar el SQL.
- **Pruebas:** casos nuevos de Bloqueos compactos en `e2e-bloqueos.js` y `facil/tests/e2e.js`, y `e2e-instalar.js` para el cartel (`npm run e2e:todo`).

## 1.3.0 · 2026-11-26

**Dos versiones en un mismo repo: la completa con cualquier agente, y una versión fácil sin servidor.**

### Versión fácil (nueva)

- **Una página privada de Claude en lugar de tu propia web.** `skill/facil/pagina.html` es la misma web de la botonera (mismo diseño, mismos mazos, mismo menú de abajo) con la base de datos de la página de Claude en lugar de Supabase: sin cuenta, sin claves, sin PIN, sin hosting. La entrada es la cuenta de Claude de la persona; los datos viven ahí.
- **`install.sh --facil`** copia el skill (con `skill/facil/`) y nada más: no pide URL ni clave, no genera secreto, no escribe `config.js` ni SQL. Se combina con `--agente` y `--skill-dir`.
- **`armar.py --artifact datos.json salida.json`** corre las mismas validaciones que la versión completa y escribe el documento que lee la página (dibujos saneados, categoría embebida, `creada`, `estado`). Una tarjeta de opciones con un plan `aplicar` solo `comun` se acepta en esta versión. Ejemplo en `skill/ejemplo/agencia.json`.
- **`SKILL.md`** gana «Qué versión usar» (completa si existe `~/.config/botonera/env`; fácil si la sesión puede publicar páginas; si no, dice cómo instalar una) y la sección de la versión fácil. El detalle va en `skill/facil/LEEME-agente.md`.
- **`facil/`**: `derivar.py` (regenera la página desde `web/index.html`; `--check` dice si está al día), el adaptador de datos, el paso «Avisar a Claude», el confeti inline y sus pruebas (`facil/tests`: `e2e.js` y `mismo-diseno.js`).
- **Qué no tiene:** avisos al celu, ícono propio, PIN, otros agentes, obstáculos ni sesiones en vuelo.

### Versión completa

- **Tres pestañas, una vista por vez:** Sesiones · Decisiones · Bloqueos. Sesiones muestra «Trabajando ahora» (con lo que cada sesión anota con `vuelo.py`), «Hechas hoy» y el archivo. Bloqueos junta «Te esperan a vos» y lo que murió con error.
- **Tarjetas nuevas:** de revisión (un solo botón, Revisado), campo `textarea` para texto largo, `detalle` plegado, imagen a pantalla completa, «Ya no aplica» cuando una tarjeta se reemplaza (`armar.py --reemplaza <clave>#<n>[:<m>]`).
- **+info con 5 opciones** (más contexto, dibujo corto, dibujo largo, escribilo distinto, otro ejemplo) y `skill/rot.md`, la guía autocontenida para reescribir la tarjeta. **«Esto es regla»** y **«Después»** (antes «Al inbox»). Rótulos: «El agente recomienda» y «Si no decidís».
- **Obstáculos:** `obstaculo.py` publica lo que solo la persona puede hacer; `pendientes.py` lista los resueltos.
- **Un solo aviso por tanda de entradas** (ráfaga) en lugar de uno por tarjeta.
- **Bloqueo del PIN temporal y creciente:** 10 fallos seguidos bloquean 15 minutos; cada tanda nueva de 10 duplica la espera (15, 30, 60… hasta 24 h) y un ingreso correcto la pone en cero. `pin.py desbloquear` la levanta; `pin.py estado` muestra hasta cuándo. Antes quedaba bloqueada hasta desbloquear.
- **Instalador:** `--agente claude|cursor|codex|otro` (codex instala en `~/.agents/skills/botonera`), reescribe la ruta del skill en `SKILL.md` y `rot.md`, `--solo-skill` (para un bot en un servidor, sin secreto), prueba de conexión (`--sin-probar` la saltea), exige `https://` salvo localhost, avisa si faltan los CLI de Supabase o Vercel, e imprime la ruta absoluta de `instalar.sql` y el comando para copiarlo.
- **Scripts:** `maestro.py` lee, en orden, las tres variables de entorno, `BM_ENV_FILE`, `~/.config/botonera/env` y `~/.config/botonera/env-bot`, y rechaza una URL `http://` que no sea localhost. `esperar.py --una-vez` consulta una vez (sale 3 si sigue abierta). `armar.py --publicar` sale con error si el servidor rechaza. `pin.py poner` ya no acepta el PIN por argumento (solo teclado oculto). `secret-bot.py` dice dónde poner el archivo en el servidor.
- **Pruebas:** `tests/prueba_instalador.sh` y ocho e2e de la web (`npm run e2e:todo`, de a un archivo por vez).
- **Docs:** README con «Elegí tu versión», sección Seguridad (qué ve cada llave, qué sale a terceros, cómo rotar), tabla por agente y «Qué no trae»; `SKILL.md` con «Si tu agente no tiene segundo plano».
- **Queda afuera de esta versión:** crear una tarea desde el celu, dictado, inbox y lecturas. La fila «Con error» se conserva.
- Migraciones nuevas (`20261121…`); `install.sh` las suma a `instalar.sql` y se pueden repetir. Actualizar desde la 1.2.x es volver a correr el instalador y pegar el SQL.

## 1.2.1 · 2026-11-07

- **El aviso de una botonera nueva lleva su título.** Con una sola, el título del aviso es el de la botonera («Volvió: <título>» si despertó de un snooze) y abajo van la categoría y «N cards por decidir». Con varias, el aviso dice «N botoneras nuevas» (o «N botoneras volvieron» si todas despertaron) y abajo van hasta 2 títulos separados por coma, con «+N» por el resto. Los títulos se recortan a 40 letras.
- **Las categorías `privada` siguen sin nombrarse.** Una botonera de una categoría marcada `privada` en `categorias.json` no muestra su título en el aviso: cuenta en el número y el aviso dice «1 botonera nueva».
- Una migración nueva (`20261107010000_bm_avisos_titulo.sql`): la función `bm_avisos_titulos` y `bm_avisos_tick` actualizada. `install.sh` la suma a `instalar.sql`; las migraciones se pueden repetir, así que actualizar desde la 1.2.0 es volver a correr el instalador y pegar el SQL.

## 1.2.0 · 2026-11-07

- **Snooze.** En la portada de cada botonera, a la izquierda (gesto, flecha ← o el botón «Snooze»), elegís cuándo vuelve: «Hoy más tarde» (antes de las 17:00), «Mañana», «El finde» o «Próximo lunes», hasta 8 días. La botonera duerme en una fila «Snoozeadas» del home con «Despertar ahora», no se envía ni se avisa por push mientras duerme, y al despertar vuelve arriba con tus marcas. Un aviso de 5 segundos con «Deshacer» cierra el gesto. Una opción marca «vence antes» si una card vence antes de que vuelva. Todas las horas se calculan en la zona horaria de tu dispositivo.
- **Portada en forma de carpeta.** La card de contexto es una carpeta del color de su categoría, con una pestaña que dice la categoría y cuántas cards trae, y una pila de cartas que asoman por arriba (una por card, hasta 4).
- **La sesión sabe del snooze.** `esperar.py` avisa una vez por snooze (`maestro: <clave> snoozeada hasta <dd-mmm HH:MM>`, en hora local de la máquina) y la sesión lo relanza sin tocar la botonera. El tope de espera pasa a 8 días.
- Una migración nueva (`20261107…`): `snooze_hasta`, `bm_snoozear` y `bm_despertar`, y `bm_lista`, `bm_recibir`, `bm_sin_cerrar`, `bm_decidir_pin` y los dos avisos aprenden de las botoneras dormidas. `install.sh` la suma a `instalar.sql`; las migraciones se pueden repetir, así que actualizar desde la 1.1.x es volver a correr el instalador y pegar el SQL.

## 1.1.1 · 2026-11-06

- **Con cualquier agente.** El README explica cómo usar la botonera con Codex, Grok, Cursor o cualquier agente que corra Python: `--skill-dir`, el `SKILL.md` como instrucciones y `BM_SESSION_ID` para agrupar las tandas.
- La web arma el link «Abrir la conversación» solo para sesiones de la app de Claude Code; las de otros agentes se muestran sin link.
- GIF de la botonera en el celu al principio del README.

## 1.1.0 · 2026-11-06

- **Editar.** La barra de la card es «No va · Editar · Va», y la fila chica suma «+info» para comentar sin decidir. Una card sí/no puede traer `campos` (hasta 5, de tipo texto, número, fecha u opción): salen cargados con lo que propuso Claude, el que cambiás queda marcado con «Antes: X» y «Volver al original», y la respuesta vuelve como `va con cambios · título → acción · campos: id=nuevo (antes viejo)`. Si cambiás un valor, salís con ‹ Volver y decidís Va, el cambio viaja igual y la card muestra «N cambios pendientes». En las cards de una opción o varias, «Editar» permite elegir y escribir qué cambia. Cmd/Ctrl+Enter equivale a «Listo» en cualquier hoja.
- **Retomar sin la sesión viva.** Cada card puede traer `aplicar`, el plan de cada respuesta posible (≤40 palabras); `armar.py` avisa cuando falta. `retomar.py <clave>` lee la respuesta y esos planes con `bm_retomar` y arma un brief que cualquier sesión nueva puede aplicar. `colgadas.py` suma «plan aplicar N/M» a cada tanda decidida y el flag `--archivar`.
- **Fila «Con error».** Arriba del home aparece lo que murió sin avisar (una tarea programada que falló, una tanda archivada con una respuesta sin aplicar) hasta que tocás «Visto». Se publica con `errores.py` (`publicar`, `desde-runs`, `--seco`).
- **Contador en el home.** Cada fila de categoría dice cuántos mazos y cuántas cards tiene («2 mazos · 5 cards»).
- **Rol de bot.** `secret-bot.py` genera un secreto aparte para agentes que no son tu sesión de Claude Code. Solo sirve con claves y `session_id` que empiezan con `bot-`: no ve las demás tandas, ni el PIN, ni publica errores. `maestro.py` también lee la config de las variables de entorno `SUPABASE_URL`, `SUPABASE_ANON_KEY` y `BM_SECRET`.
- Dos migraciones nuevas (`20261106…`); `install.sh` las suma a `instalar.sql`. Las migraciones se pueden repetir, así que actualizar desde la 1.0.x es volver a correr el instalador y pegar el SQL.
- `tests/e2e-editar.js`: 23 casos de la web con Playwright, sin Supabase. `tests/prueba_local.py` suma los chequeos de campos, retomar, errores y rol de bot.

## 1.0.0 · 2026-11-05

Primera versión pública.

- `/botonera` para Claude Code: junta las decisiones pendientes, las arma como cards con recomendación, contexto e impacto, y las publica en tu botonera.
- Web para decidir en swipe desde el celu: entra con PIN de 4 dígitos, se instala como app, tres tipos de card (sí/no, una opción, varias), comentario por card y comentario final del envío.
- La respuesta vuelve sola a la sesión que preguntó (`esperar.py`), y `marcar.py` cierra el loop: la web muestra qué se aplicó.
- Avisos push en el celu cuando llega una botonera nueva y cuando una card vence hoy o mañana, con silencio de 22 a 8 en tu zona horaria. Los avisos llevan solo conteos y nombres de categoría.
- Categorías del home editables en `categorias.json`; las marcadas `privada` no se nombran en los avisos.
- Una sola migración SQL para tu propio proyecto Supabase, con todo detrás de funciones: la clave pública sola no lee nada.
- `install.sh`: copia el skill, guarda tu config local y te deja el SQL listo para pegar. `tests/prueba_local.py` prueba el loop entero contra un Supabase local.
