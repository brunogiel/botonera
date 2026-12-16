/* E2E de arranque: PIN (stub) -> home -> cada pestaña -> abrir un mazo -> decidir -> enviar -> salir.
 * Con page.on('pageerror') y console.error en 0, y un chequeo que falla si la página llama a una RPC que no esté en la lista permitida.
 * También prueba la pantalla del PIN: PIN incorrecto, y el bloqueo temporal con y sin el tiempo en la respuesta de bm_entrar.
 * Y las otras dos pantallas de entrada, que salen según el acceso de config.js: 'usuario' (usuario y contraseña) y 'supabase' (cuenta y código).
 * Uso: NODE_PATH=<carpeta con playwright> node tests/e2e-arranque.js
 */
const A = require('./arnes/arnes');
const R = A.nuevoReporte('e2e-arranque');
const PERMITIDAS = new Set(A.rpcPermitidas());

async function pin(page, v) { await page.fill('#i-pin', v); await A.sleep(500); }

async function flujo() {
  const { ctx, page } = await A.ctxNuevo(A.escenario('completo'), { sinToken: true });
  try {
    await page.goto(A.url()); await page.waitForSelector('#i-pin', { timeout: 10000 });
    R.reg('pin-pantalla', 'Sin sesión pide el PIN y no llama a ninguna RPC', (await page.evaluate(() => window.__rpcs.length)) === 0);
    await pin(page, '9999');
    const m1 = await page.locator('#aviso').innerText();
    R.reg('pin-malo', 'PIN incorrecto: dice cuántos intentos quedan', /Te quedan 9 intentos/.test(m1), m1);
    await pin(page, '1234');
    await page.waitForSelector('.hrow', { timeout: 10000 });
    R.reg('home', 'Con el PIN bueno entra al home en Decisiones', (await page.evaluate(() => window.__pestanas().tab)) === 'decisiones');
    for (const t of ['sesiones', 'bloqueos', 'decisiones']) {
      await page.tap(`[data-tab="${t}"]`); await A.sleep(450);
      R.reg('tab-' + t, `Pestaña ${t} abre`, (await page.evaluate(() => window.__pestanas().tab)) === t);
    }
    await A.entrarAlMazo(page, '.hrow:has-text("Casa")');
    await A.tap(page, '[data-a="go"]'); await A.libre(page);
    const resp = await A.enviar(page);
    R.reg('decidir', 'Abrir un mazo, decidir y enviar: bm_decidir_pin recibe «1. va · …»', /(^|\n)1\. va · Card c1/.test(resp), resp);
    await A.sleep(600);
    await A.tap(page, '[data-a="home"]'); await page.waitForSelector('#b-salir', { state: 'visible', timeout: 8000 }); await A.sleep(400);
    await page.tap('#b-salir'); await page.waitForSelector('#i-pin', { timeout: 8000 });
    const rpcs = await page.evaluate(() => window.__rpcs.map(r => r.nombre));
    R.reg('salir', 'Salir llama a bm_salir y vuelve a la pantalla del PIN', rpcs.includes('bm_salir') && !(await page.evaluate(() => localStorage.getItem('bm-token'))));
    const fuera = [...new Set(rpcs.filter(n => !PERMITIDAS.has(n)))];
    R.reg('rpc', 'Cero RPC fuera de la lista permitida', fuera.length === 0, fuera.length ? fuera.join(', ') : [...new Set(rpcs)].sort().join(', '));
    R.reg('errores', 'Sin pageerror ni console.error', page.errores.length === 0 && page.consola.length === 0, page.errores.concat(page.consola).join(' | '));
    R.reg('terceros', 'Lo único que pide a terceros son las fuentes de Google', [...(ctx.terceros || [])].every(h => /^fonts\.(googleapis|gstatic)\.com$/.test(h)), [...(ctx.terceros || [])].join(', '));
  } finally { await ctx.close(); }
}

async function usuario() {
  const { ctx, page } = await A.ctxNuevo(A.escenario('simple'), { sinToken: true, acceso: 'usuario' });
  const aviso = () => page.locator('#aviso').innerText();
  const llenar = async (u, c) => { await page.fill('#i-usr', u); await page.fill('#i-con', c); await page.tap('#b-usr'); await A.sleep(300); };
  try {
    await page.goto(A.url()); await page.waitForSelector('#i-usr', { timeout: 10000 });
    R.reg('usr-pantalla', 'Con acceso usuario pide usuario y contraseña, sin PIN y sin llamar a ninguna RPC',
      !(await page.locator('#i-pin').count()) && (await page.evaluate(() => window.__rpcs.length)) === 0);
    const at = await page.evaluate(() => ['i-usr', 'i-con'].map(id => { const n = document.getElementById(id); return [n.type, n.autocomplete, parseFloat(getComputedStyle(n).fontSize)]; }));
    R.reg('usr-gestor', 'El gestor de contraseñas reconoce los campos, y el iPhone no hace zoom', JSON.stringify(at) === JSON.stringify([['text', 'username', 16], ['password', 'current-password', 16]]), JSON.stringify(at));
    await llenar(A.USUARIO, '');
    R.reg('usr-vacio', 'Sin contraseña avisa y no llama a la base', /Falta la contraseña/.test(await aviso()) && (await page.evaluate(() => window.__rpcs.length)) === 0, await aviso());
    await llenar(A.USUARIO, 'otra-contrasena');
    R.reg('usr-malo', 'Credenciales malas: no dice cuál falló ni cuántos intentos quedan, conserva el usuario y limpia la contraseña',
      (await aviso()) === 'Usuario o contraseña incorrectos.' && (await page.inputValue('#i-usr')) === A.USUARIO && (await page.inputValue('#i-con')) === '', await aviso());
    R.reg('usr-ancho', 'Sin scroll horizontal', await A.sinScrollHorizontal(page));
    await page.fill('#i-con', A.CONTRASENA); await page.press('#i-con', 'Enter');
    await page.waitForSelector('.hrow', { timeout: 10000 });
    R.reg('usr-entra', 'Con las buenas entra, también con Enter, y guarda el token y no la contraseña',
      await page.evaluate(c => localStorage.getItem('bm-token') === 'token-falso' && !JSON.stringify(localStorage).includes(c), A.CONTRASENA));
    await page.evaluate(() => { window.__arnes.tokenMalo = true; window.dispatchEvent(new Event('focus')); });
    await page.waitForSelector('#i-usr', { timeout: 8000 });
    R.reg('usr-vence', 'Si la sesión vence vuelve a pedir el usuario, no el PIN', !(await page.locator('#i-pin').count()));
    R.reg('usr-errores', 'Usuario: sin pageerror ni console.error', page.errores.length === 0 && page.consola.length === 0, page.errores.concat(page.consola).join(' | '));
  } finally { await ctx.close(); }
}

async function cuentaAbrir(extra) {
  const r = await A.ctxNuevo(A.escenario('simple', { cuenta: Object.assign({ mail: A.MAIL, codigo: A.CODIGO, uid: 'ana', dueña: 'ana', app: true }, extra || {}) }), { sinToken: true, acceso: 'supabase' });
  await r.page.goto(A.url()); await r.page.waitForSelector('#i-usr', { timeout: 10000 });
  r.entrar = async c => { await r.page.fill('#i-usr', A.MAIL); await r.page.fill('#i-con', c || A.CONTRASENA); await r.page.tap('#b-usr'); await A.sleep(400); };
  r.aviso = () => r.page.locator('#aviso').innerText();
  r.llamadas = () => r.page.evaluate(() => window.__rpcs.map(x => x.nombre));
  return r;
}

async function cuenta() {
  const { ctx, page, entrar, aviso, llamadas } = await cuentaAbrir();
  try {
    R.reg('cta-pantalla', 'Con acceso supabase pide mail y contraseña, sin llamar a nada', (await page.getAttribute('#i-usr', 'type')) === 'email' && (await llamadas()).length === 0);
    await entrar('otra-contrasena');
    R.reg('cta-malo', 'Contraseña mala: avisa y no pide el código', (await aviso()) === 'Mail o contraseña incorrectos.' && !(await page.locator('#i-cod').count()), await aviso());
    await entrar();
    R.reg('cta-codigo', 'Con la contraseña buena pide el código, sin QR y sin haber entrado',
      (await page.locator('#i-cod').count()) === 1 && !(await page.locator('#qr').count()) && !(await page.evaluate(() => localStorage.getItem('bm-token'))));
    await page.fill('#i-cod', '000000'); await A.sleep(400);
    R.reg('cta-codigo-malo', 'Código equivocado: avisa, limpia y deja probar de nuevo', /^Ese código no es/.test(await aviso()) && (await page.inputValue('#i-cod')) === '', await aviso());
    await page.fill('#i-cod', A.CODIGO); await page.waitForSelector('.hrow', { timeout: 10000 });
    const ll = await llamadas();
    R.reg('cta-entra', 'Con el código entra sin tocar nada más, carga la lista con la clave pública y cierra la cuenta de Supabase',
      (await page.evaluate(() => localStorage.getItem('bm-token'))) === 'token-falso' && ll.includes('auth.signOut') && ll.includes('bm_lista') && !ll.includes('auth.enroll'), ll.join(', '));
    R.reg('cta-errores', 'Cuenta: sin pageerror ni console.error', page.errores.length === 0 && page.consola.length === 0, page.errores.concat(page.consola).join(' | '));
  } finally { await ctx.close(); }
}

async function cuentaAlta() {
  const { ctx, page, entrar, llamadas } = await cuentaAbrir({ app: false, aMedias: true });
  try {
    await entrar(); await page.waitForSelector('#qr', { timeout: 8000 });
    const v = await page.evaluate(() => { const q = document.getElementById('qr'); return { ancho: q.naturalWidth, clave: document.getElementById('clave').textContent, link: document.getElementById('a-otp').getAttribute('href') }; });
    R.reg('alta-qr', 'La primera vez muestra el QR, la clave y el link para la app del celu; descarta un alta a medias',
      v.ancho > 0 && v.clave === 'CLAVEDEPRUEBA' && /^otpauth:/.test(v.link) && (await llamadas()).includes('auth.unenroll'), JSON.stringify(v));
    R.reg('alta-ancho', 'Alta sin scroll horizontal', await A.sinScrollHorizontal(page));
    await page.fill('#i-cod', A.CODIGO); await page.waitForSelector('.hrow', { timeout: 10000 });
    R.reg('alta-entra', 'Con el primer código entra', page.errores.length === 0);
  } finally { await ctx.close(); }
}

async function cuentaMotivo(nombre, extra, regex) {
  const { ctx, page, entrar, aviso } = await cuentaAbrir(extra);
  try {
    await entrar(); await A.sleep(200);
    const m = await aviso();
    R.reg(nombre, `Cuenta: ${nombre}`, regex.test(m) && (await page.locator('#i-usr').count()) === 1 && !(await page.evaluate(() => localStorage.getItem('bm-token'))) && page.errores.length === 0, m);
  } finally { await ctx.close(); }
}

async function usuarioMotivo(nombre, extra, regex) {
  const { ctx, page } = await A.ctxNuevo(A.escenario('simple', extra), { sinToken: true, acceso: 'usuario' });
  try {
    await page.goto(A.url()); await page.waitForSelector('#i-usr', { timeout: 10000 });
    await page.fill('#i-usr', A.USUARIO); await page.fill('#i-con', A.CONTRASENA); await page.tap('#b-usr'); await A.sleep(300);
    const m = await page.locator('#aviso').innerText();
    R.reg(nombre, `Usuario: ${nombre}`, regex.test(m) && !(await page.locator('.hrow').count()) && page.errores.length === 0, m);
  } finally { await ctx.close(); }
}

async function bloqueo(nombre, resp, regex) {
  const { ctx, page } = await A.ctxNuevo(A.escenario('simple', { bloqueo: resp }), { sinToken: true });
  try {
    await page.goto(A.url()); await page.waitForSelector('#i-pin', { timeout: 10000 });
    await pin(page, '1234');
    const m = await page.locator('#aviso').innerText();
    R.reg(nombre, `Bloqueo del PIN: ${nombre}`, regex.test(m) && !(await page.locator('.hrow').count()) && page.errores.length === 0, m);
  } finally { await ctx.close(); }
}

(async () => {
  let ok = false;
  try {
    await A.levantar();
    await flujo();
    await bloqueo('con-espera', { ok: false, motivo: 'bloqueado', hasta: new Date(Date.now() + 15 * 60e3).toISOString(), espera_seg: 900 }, /^Demasiados intentos\. Probá de nuevo en 15 minutos\. .*pin\.py desbloquear/);
    await bloqueo('con-hasta', { ok: false, motivo: 'bloqueado', hasta: new Date(Date.now() + 30 * 60e3 + 5000).toISOString() }, /^Demasiados intentos\. Probá de nuevo en 31 minutos\. .*pin\.py desbloquear/);
    await bloqueo('sin-tiempo', { ok: false, motivo: 'bloqueado' }, /^Demasiados intentos\. Probá de nuevo más tarde\. .*pin\.py desbloquear/);
    await usuario();
    await usuarioMotivo('usr-bloqueado', { bloqueo: { ok: false, motivo: 'bloqueado', espera_seg: 900 } }, /^Demasiados intentos\. Probá de nuevo en 15 minutos\. /);
    await usuarioMotivo('usr-sin-usuario', { usuario: null }, /^Todavía no hay usuario puesto\. Corré pin\.py usuario/);
    await cuenta();
    await cuentaAlta();
    await cuentaMotivo('cta-otra', { uid: 'intruso' }, /^Esa cuenta no es la de esta botonera\.$/);
    await cuentaMotivo('cta-sin-poner', { dueña: null }, /^Todavía no hay una cuenta puesta\. Corré pin\.py supabase/);
    await cuentaMotivo('cta-limite', { error: 'over_request_rate_limit', status: 429 }, /^Demasiados intentos\./);
    await cuentaMotivo('cta-sin-mfa', { app: false, sinMfa: true }, /^Tu proyecto de Supabase tiene apagados los códigos\./);
  } finally { ok = R.fin(); await A.cerrar(); }
  process.exit(ok ? 0 : 1);
})();
