/* E2E de Hoy: la pestaña con la mañana, los conteos de Decidir y Bloqueos, las tareas por estado y la salud de Vada que publica el bot (bm_hoy).
 * Cubre: abre en Hoy sin pedirlo, «sin datos» cuando falta el documento, el cartel de documento viejo y que un link que no es https no se pinta.
 * Uso: NODE_PATH=<carpeta con playwright> node tests/e2e-hoy.js
 */
const A = require('./arnes/arnes');
const R = A.nuevoReporte('e2e-hoy');
const home = page => page.evaluate(() => document.getElementById('home').innerText);
const cierre = (page, n) => R.reg(n, 'Sin errores de página ni de consola', page.errores.length === 0 && page.consola.length === 0, page.errores.concat(page.consola).join(' | '));
async function abrir(page, esperar) { await page.goto(A.url()); await page.waitForSelector('#tabs', { timeout: 10000 }); await page.waitForSelector(esperar || '.hoy-cab', { timeout: 8000 }); await A.sleep(500); }

(async () => {
  let ok = false;
  try {
    await A.levantar();
    // 1. abre en Hoy (sin __tabInicial: lo que ve Piotr) y pinta el documento
    let { ctx, page } = await A.ctxNuevo(A.escenario('hoy'), { tab: 'hoy' });
    try {
      await abrir(page);
      const t = await home(page);
      R.reg('mañana', 'La mañana trae la fecha, el clima con paraguas, la agenda, el cumpleaños y el mail', /lunes 16 de noviembre/i.test(t) && /21° a 29°, tormenta · llevá paraguas/.test(t) && /09:30 Reunión con Bruno/.test(t) && /Ana/.test(t) && /Bruno: Propuesta/.test(t), t.slice(0, 300));
      R.reg('actualizado', 'Dice cuándo se actualizó y no avisa que está vieja', /actualizado hace 1 min/.test(t) && !/no actualiza/.test(t), t.slice(0, 60));
      R.reg('tareas', 'Las tareas salen por estado: necesita respuesta (con su pregunta), corriendo y terminadas', /Necesita tu respuesta · 1/.test(t) && /¿Para qué fecha\?/.test(t) && /Corriendo · 1/.test(t) && /Terminadas · 1/.test(t), t);
      R.reg('salud', 'Vada: todo en orden', /Todo en orden/.test(t));
      const nums = await page.evaluate(() => Array.from(document.querySelectorAll('.hoy-btn b')).map(b => b.innerText));
      R.reg('conteos', 'Por decidir y Bloqueos salen de lo que la web ya leyó (no son «–»)', nums.length === 2 && nums.every(n => /^\d+$/.test(n)), nums.join(','));
      const tab = await page.evaluate(() => window.__pestanas().tab);
      R.reg('abre-en-hoy', 'La pestaña activa es Hoy', tab === 'hoy', tab);
      // el link de una tarea es https y se abre afuera
      const href = await page.locator('.hoy-lnk').first().getAttribute('href');
      R.reg('link', 'El link de la tarea corriendo es https', href === 'https://claude.ai/code/x', href);
      // los botones llevan a su pestaña
      await page.locator('[data-home="hoy-ir-bloqueos"]').tap(); await A.sleep(300);
      R.reg('ir-bloqueos', 'Tocar el conteo de Bloqueos abre Bloqueos', (await page.evaluate(() => window.__pestanas().tab)) === 'bloqueos');
      cierre(page, 'hoy-1');
    } finally { await ctx.close(); }

    // 1b. contraste: el home es crema con tinta oscura también en modo oscuro; Hoy no puede quedar oscuro sobre oscuro
    for (const esquema of ['dark', 'light']) {
      ({ ctx, page } = await A.ctxNuevo(A.escenario('hoy'), { tab: 'hoy', colorScheme: esquema }));
      try {
        await abrir(page);
        const c = await page.evaluate(() => {
          const lum = rgb => { const v = rgb.match(/[\d.]+/g).slice(0, 3).map(Number).map(x => { x /= 255; return x <= .03928 ? x / 12.92 : Math.pow((x + .055) / 1.055, 2.4); }); return .2126 * v[0] + .7152 * v[1] + .0722 * v[2]; };
          const fondo = el => { for (; el; el = el.parentElement) { const b = getComputedStyle(el).backgroundColor; if (!/rgba\(0, 0, 0, 0\)|transparent/.test(b)) return b; } return 'rgb(255,255,255)'; };
          return Array.from(document.querySelectorAll('.hoy-t, .hoy-ul li, .hoy-tarea b, .hoy-clima, .hoy-btn b, .hoy-lnk')).map(e => {
            const a = lum(getComputedStyle(e).color), b = lum(fondo(e)), hi = Math.max(a, b), lo = Math.min(a, b);
            return { t: e.className || e.tagName, r: Math.round((hi + .05) / (lo + .05) * 10) / 10 };
          });
        });
        const peor = c.reduce((m, x) => x.r < m.r ? x : m, { r: 99 });
        R.reg('contraste-' + esquema, 'En modo ' + esquema + ' el texto de Hoy se lee (contraste >= 4.5)', c.length > 5 && peor.r >= 4.5, JSON.stringify(peor) + ' de ' + c.length);
      } finally { await ctx.close(); }
    }

    // 2. sin el documento (migración sin aplicar): la pestaña anda y dice «sin datos»
    ({ ctx, page } = await A.ctxNuevo(A.escenario('completo'), { tab: 'hoy' }));
    try {
      await abrir(page);
      const t = await home(page);
      R.reg('sin-doc', 'Sin bm_hoy dice «sin datos» y mantiene los conteos', /sin datos/i.test(t) && (await page.locator('.hoy-btn').count()) === 2, t.slice(0, 200));
      R.reg('sin-doc-consola', 'La RPC que falla no rompe la página', page.errores.length === 0, page.errores.join(' | '));
    } finally { await ctx.close(); }

    // 3. documento viejo: se dice, y la salud no se muestra como «en orden»
    const viejo = A.escenario('hoy'); viejo.hoy.updated_at = A.iso(40 * 60e3);
    ({ ctx, page } = await A.ctxNuevo(viejo, { tab: 'hoy' }));
    try {
      await abrir(page);
      const t = await home(page);
      R.reg('viejo', 'Con 40 min de antigüedad avisa que Vada puede estar caída y no dice «Todo en orden»', /Vada no actualiza hace 40 min/.test(t) && !/Todo en orden/.test(t), t.slice(0, 120));
    } finally { await ctx.close(); }

    // 4. una versión del documento que la web no conoce se trata como sin datos; un link que no es https no se pinta
    const v2 = A.escenario('hoy'); v2.hoy.datos.v = 2;
    ({ ctx, page } = await A.ctxNuevo(v2, { tab: 'hoy' }));
    try {
      await abrir(page);
      R.reg('version', 'v=2 es «sin datos»', /sin datos/i.test(await home(page)));
    } finally { await ctx.close(); }
    const mal = A.escenario('hoy'); mal.hoy.datos.tareas[0].link = 'javascript:alert(1)';
    ({ ctx, page } = await A.ctxNuevo(mal, { tab: 'hoy' }));
    try {
      await abrir(page);
      R.reg('link-malo', 'Un link que no es https no se pinta', (await page.locator('.hoy-lnk').count()) === 0);
    } finally { await ctx.close(); }

    // 5. sin pedir nada abre en Hoy; con ?c= abre Decidir
    ({ ctx, page } = await A.ctxNuevo(A.escenario('hoy'), { tab: 'hoy' }));
    try {
      await page.addInitScript(() => { delete window.__tabInicial; });
      await page.goto(A.url() + '?c=e2e-trabajo-a'); await page.waitForSelector('#tabs', { timeout: 10000 }); await A.sleep(500);
      R.reg('c-abre-decidir', 'Con ?c=<clave> la pestaña es Decidir', (await page.evaluate(() => window.__pestanas().tab)) === 'decisiones');
    } finally { await ctx.close(); }

  } finally { ok = R.fin(); await A.cerrar(); }
  process.exit(ok ? 0 : 1);
})();
