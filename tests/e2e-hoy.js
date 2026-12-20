/* E2E de Hoy (centro: fecha, lo urgente, Decidir, borradores, agenda), Tareas (izquierda: espera, en curso) y Vada (derecha: salud de Vada y del cerebro) con el documento que publica el bot (bm_hoy).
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
    // 1. Hoy es la pestaña del centro y abre sola: fecha y clima, lo urgente, Decidir ahora, borradores y agenda plegada
    let { ctx, page } = await A.ctxNuevo(A.escenario('hoy'), { tab: 'hoy' });
    try {
      await abrir(page, '.hoy-cab1');
      const t = await home(page);
      R.reg('cabecera', 'La cabecera trae la fecha y el clima con paraguas en una línea', /lunes 16 de noviembre/i.test(t) && /21° a 29°, tormenta · llevá paraguas/.test(t), t.slice(0, 200));
      R.reg('decidir-ahora', 'Decidir ahora y las categorías están en el mismo Hoy', /Decidir ahora/.test(t) && (await page.locator('.hrow').count()) >= 1, t.slice(0, 400));
      R.reg('agenda', 'La agenda y los mails sin contestar van plegados, cada uno en lo suyo', (await page.locator('details.hoy-agenda:not(.hoy-mails)').count()) === 1 && /Agenda de hoy · 1 evento/.test(t) && /Mail sin contestar · 1/.test(t), t);
      await page.locator('details.hoy-agenda:not(.hoy-mails) summary').tap(); await page.locator('details.hoy-mails summary').tap(); await A.sleep(200);
      const ag = await page.evaluate(() => document.querySelector('details.hoy-agenda:not(.hoy-mails)').innerText);
      const ml = await page.evaluate(() => document.querySelector('details.hoy-mails').innerText);
      R.reg('agenda-dentro', 'Plegada: 09:30 Reunión con Bruno y Ana; los mails: Bruno: Propuesta', /09:30 Reunión con Bruno/.test(ag) && /Ana/.test(ag) && /Bruno: Propuesta/.test(ml), ag + ' | ' + ml);
      R.reg('sin-secciones-viejas', 'Ya no están «Para hoy», «Tareas» ni la salud de Vada dentro de Hoy', !/Para hoy|Terminadas|Todo en orden/i.test(t), t);
      R.reg('abre-en-hoy', 'La pestaña activa es la del centro (Hoy)', (await page.evaluate(() => window.__pestanas().tab)) === 'decisiones');
      await page.waitForSelector('.hoy-urg', { timeout: 8000 });
      const filas = await page.evaluate(() => Array.from(document.querySelectorAll('.hoy-urg .hoy-u')).map(e => e.innerText.replace(/\s+/g, ' ').trim()));
      R.reg('urgente-hay', 'Lo urgente aparece con la tarea que espera respuesta y los bloqueos en una línea; los borradores no se repiten ahí', filas.length >= 1 && filas.length <= 4 && filas.some(x => /Precios de envíos/.test(x)) && filas.some(x => /bloqueos te esperan/.test(x)) && !filas.some(x => /Proofpoint/.test(x)) && !filas.some(x => /Mail sin contestar/.test(x)), filas.join(' | '));
      const bor = await page.evaluate(() => Array.from(document.querySelectorAll('.hoy-bor li')).map(e => e.innerText.replace(/\s+/g, ' ').trim()));
      R.reg('borradores', 'Borradores listos lista los dos, con su destinatario', bor.length === 2 && /Proofpoint/.test(bor[0]) && /para Maria/.test(bor[0]), bor.join(' | '));
      const links = await page.evaluate(() => Array.from(document.querySelectorAll('.hoy-bor a')).map(a => a.getAttribute('href')));
      R.reg('borrador-https', 'Solo el link https se pinta; javascript: no', links.length === 1 && links[0].startsWith('https://'), links.join(','));
      const puntos = await page.evaluate(() => Array.from(document.querySelectorAll('.hoy-d')).map(e => e.getAttribute('style')));
      R.reg('puntos', 'El color del objetivo sale como punto; un color que no es #hex no se pinta', puntos.some(x => /#8ECAC8/i.test(x)) && !puntos.some(x => /url\(|red/.test(x)), puntos.join(' | '));
      // el orden y el tope, con un reloj controlado: la función es pura
      const r = await page.evaluate(() => {
        const ahora = new Date(2026, 10, 16, 8, 0);
        const d = { dia: '2026-11-16', manana: { dia: '2026-11-16', agenda: [{ hora: 'Todo el día', titulo: 'Navidad' }, { hora: '09:30', titulo: 'Bruno' }, { hora: '14:00', titulo: 'Tarde' }], mails: ['A: uno', 'B: dos'] },
          tareas: [{ estado: 'espera', titulo: 'T1', pregunta: '¿cuándo?' }, { estado: 'lista', titulo: 'T2' }],
          borradores: [{ asunto: 'Borrador 1', link: 'https://x.y/z', cat: { color: '#8ECAC8' } }] };
        return { todo: window.__hoyUrgente(d, { hoy: 2 }, [{ titulo: 'Bloq' }], ahora).map(x => x.k), solo: window.__hoyUrgente(null, null, [], ahora).length,
          viejo: window.__hoyUrgente({ dia: '2026-11-15', manana: { dia: '2026-11-15', agenda: [{ hora: '09:30', titulo: 'Ayer' }] } }, null, [], ahora).length };
      });
      R.reg('urgente-orden', 'Orden: tarea, evento en 3 h, vence hoy, bloqueo, borrador; el mail queda afuera por el tope de 5; «Todo el día» y las 14:00 no cuentan', JSON.stringify(r.todo) === JSON.stringify(['tarea', 'evento', 'vence', 'bloqueo', 'borrador']), JSON.stringify(r.todo));
      R.reg('urgente-vacio', 'Sin nada urgente dice «Nada urgente»; un documento de otro día no aporta eventos', r.solo === 0 && r.viejo === 0 && /Nada urgente/.test(await page.evaluate(() => window.__hoyUrgenteHTML([]))));
      cierre(page, 'hoy-1');
    } finally { await ctx.close(); }

    // 2. Tareas (izquierda): necesitan tu respuesta y en curso; las terminadas no van acá (están en Resultados)
    ({ ctx, page } = await A.ctxNuevo(A.escenario('hoy'), { tab: 'tareas' }));
    try {
      await abrir(page, '#res-q');
      const t = await home(page);
      R.reg('tareas-grupos', 'Tareas trae «Necesitan tu respuesta · 1» (con su pregunta) y «En curso · 1»', /Necesitan tu respuesta · 1/i.test(t) && /¿Para qué fecha\?/.test(t) && /En curso · 1/i.test(t), t.slice(0, 300));
      R.reg('tareas-sin-terminadas', 'Las terminadas no se listan como tarea', !/Terminadas/i.test(t), t.slice(0, 200));
      const href = await page.locator('.tar-i .hoy-lnk').first().getAttribute('href');
      R.reg('link', 'El link de la tarea corriendo es https', href === 'https://claude.ai/code/x', href);
      R.reg('tab-tareas', 'La pestaña de la izquierda es Tareas', (await page.evaluate(() => window.__pestanas().tab)) === 'resultados');
      cierre(page, 'tareas-1');
    } finally { await ctx.close(); }

    // 3. Vada (derecha): la salud de Vada y la del cerebro
    const conCerebro = A.escenario('hoy'); conCerebro.hoy.datos.salud.cerebro = { paginas: 4145, sync_at: A.iso(22 * 3600e3), ok: true, avisos: [] };
    ({ ctx, page } = await A.ctxNuevo(conCerebro, { tab: 'vada' }));
    try {
      await abrir(page, '.vs');
      const t = await home(page);
      R.reg('salud-vada', 'Salud: Vada, todo en orden', /Vada\s+todo en orden/i.test(t), t.slice(-200));
      R.reg('salud-cerebro', 'Salud: Cerebro con sus páginas y hace cuánto se sincronizó', /Cerebro\s+4\.145 páginas · sincronizado hace 22 h/.test(t), t.slice(-250));
      R.reg('sin-hechas', 'Vada no lista «Hechas hoy»', !/Hechas hoy/i.test(t), t.slice(0, 200));
      cierre(page, 'vada-1');
    } finally { await ctx.close(); }
    const mala = A.escenario('hoy'); mala.hoy.datos.salud.cerebro = { paginas: 4145, sync_at: A.iso(34 * 3600e3), ok: false, avisos: ['sin sincronizar hace 34 h'] };
    ({ ctx, page } = await A.ctxNuevo(mala, { tab: 'vada' }));
    try {
      await abrir(page, '.vs');
      const t = await home(page);
      R.reg('cerebro-mal', 'Un cerebro con problema lo dice en la salud', /sin sincronizar hace 34 h/.test(t) && /4\.145 páginas/.test(t) && (await page.locator('.vs-v.mal').count()) === 1, t.slice(-250));
    } finally { await ctx.close(); }

    // 4. contraste: el home es crema con tinta oscura también en modo oscuro; Hoy no puede quedar oscuro sobre oscuro
    for (const esquema of ['dark', 'light']) {
      ({ ctx, page } = await A.ctxNuevo(A.escenario('hoy'), { tab: 'hoy', colorScheme: esquema }));
      try {
        await abrir(page, '.hoy-cab1');
        const c = await page.evaluate(() => {
          const lum = rgb => { const v = rgb.match(/[\d.]+/g).slice(0, 3).map(Number).map(x => { x /= 255; return x <= .03928 ? x / 12.92 : Math.pow((x + .055) / 1.055, 2.4); }); return .2126 * v[0] + .7152 * v[1] + .0722 * v[2]; };
          const fondo = el => { for (; el; el = el.parentElement) { const b = getComputedStyle(el).backgroundColor; if (!/rgba\(0, 0, 0, 0\)|transparent/.test(b)) return b; } return 'rgb(255,255,255)'; };
          return Array.from(document.querySelectorAll('.hoy-cab1, .hoy-cab1 b, .hoy-ul li, .hoy-u b, .hoy-lnk, .hoy-agenda summary')).map(e => {
            const a = lum(getComputedStyle(e).color), b = lum(fondo(e)), hi = Math.max(a, b), lo = Math.min(a, b);
            return { t: e.className || e.tagName, r: Math.round((hi + .05) / (lo + .05) * 10) / 10 };
          });
        });
        const peor = c.reduce((m, x) => x.r < m.r ? x : m, { r: 99 });
        R.reg('contraste-' + esquema, 'En modo ' + esquema + ' el texto de Hoy se lee (contraste >= 4.5)', c.length > 4 && peor.r >= 4.5, JSON.stringify(peor) + ' de ' + c.length);
      } finally { await ctx.close(); }
    }

    // 5. sin el documento (migración sin aplicar): Hoy anda con Decidir y Vada dice «sin datos»
    ({ ctx, page } = await A.ctxNuevo(A.escenario('completo'), { tab: 'hoy' }));
    try {
      await abrir(page, '.hrow');
      R.reg('sin-doc', 'Sin bm_hoy, Hoy sigue mostrando Decidir', /Decidir ahora/.test(await home(page)));
      await page.evaluate(() => window.__pestanas.ir('vada')); await A.sleep(400);
      R.reg('sin-doc-vada', 'Y Vada dice «sin datos» en la salud', /sin datos/i.test(await home(page)));
      R.reg('sin-doc-consola', 'La RPC que falla no rompe la página', page.errores.length === 0, page.errores.join(' | '));
    } finally { await ctx.close(); }

    // 6. documento viejo: Hoy avisa y la salud no dice «todo en orden»
    const viejo = A.escenario('hoy'); viejo.hoy.updated_at = A.iso(40 * 60e3);
    ({ ctx, page } = await A.ctxNuevo(viejo, { tab: 'hoy' }));
    try {
      await abrir(page, '.hoy-cab1');
      R.reg('viejo-hoy', 'Con 40 min de antigüedad Hoy avisa que Vada puede estar caída', /Vada no actualiza hace 40 min/.test(await home(page)));
      await page.evaluate(() => window.__pestanas.ir('vada')); await A.sleep(400);
      const t = await home(page);
      R.reg('viejo-vada', 'Y en Vada la salud no dice «todo en orden»', /no actualiza hace 40 min/.test(t) && !/todo en orden/i.test(t), t.slice(-200));
    } finally { await ctx.close(); }

    // 7. una versión del documento que la web no conoce se trata como sin datos; un link que no es https no se pinta
    const v2 = A.escenario('hoy'); v2.hoy.datos.v = 2;
    ({ ctx, page } = await A.ctxNuevo(v2, { tab: 'vada' }));
    try {
      await abrir(page, '.vs');
      R.reg('version', 'v=2 es «sin datos»', /sin datos/i.test(await home(page)));
    } finally { await ctx.close(); }
    const mal = A.escenario('hoy'); mal.hoy.datos.tareas[0].link = 'javascript:alert(1)';
    ({ ctx, page } = await A.ctxNuevo(mal, { tab: 'tareas' }));
    try {
      await abrir(page, '#res-q');
      R.reg('link-malo', 'Un link que no es https no se pinta', (await page.locator('.tar-i .hoy-lnk').count()) === 0);
    } finally { await ctx.close(); }

    // 8. los nombres de siempre y los nuevos llevan a la pestaña que corresponde; ?c= abre Hoy con el mazo
    for (const [q, esperada] of [['hoy', 'decisiones'], ['decisiones', 'decisiones'], ['tareas', 'resultados'], ['resultados', 'resultados'], ['sesiones', 'bloqueos'], ['bloqueos', 'bloqueos'], ['vada', 'bloqueos']]) {
      ({ ctx, page } = await A.ctxNuevo(A.escenario('hoy'), {}));
      try {
        await page.addInitScript(() => { delete window.__tabInicial; });
        await page.goto(A.url() + '?tab=' + q); await page.waitForSelector('#tabs', { timeout: 10000 }); await A.sleep(400);
        R.reg('alias-' + q, '?tab=' + q + ' abre la pestaña ' + esperada, (await page.evaluate(() => window.__pestanas().tab)) === esperada);
      } finally { await ctx.close(); }
    }
    ({ ctx, page } = await A.ctxNuevo(A.escenario('hoy'), {}));
    try {
      await page.addInitScript(() => { delete window.__tabInicial; });
      await page.goto(A.url() + '?c=e2e-trabajo-a'); await page.waitForSelector('#tabs', { timeout: 10000 }); await A.sleep(500);
      R.reg('c-abre-decidir', 'Con ?c=<clave> la pestaña es la de Hoy (Decidir)', (await page.evaluate(() => window.__pestanas().tab)) === 'decisiones');
    } finally { await ctx.close(); }

  } finally { ok = R.fin(); await A.cerrar(); }
  process.exit(ok ? 0 : 1);
})();
