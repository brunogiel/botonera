/* E2E de «Patear» (snooze sin fecha): el sheet «¿Cuándo vuelve?» en el celu y en la compu (orden, relojitos, sin rótulos, sin color),
 * la RPC bm_snoozear_sin_fecha con su aviso «Snoozeada sin fecha · Deshacer» y el error, y Snoozeadas con «sin fecha» al final.
 * Uso: NODE_PATH=<carpeta con playwright> node tests/e2e-sin-fecha.js
 */
const A = require('./arnes/arnes');
const R = A.nuevoReporte('e2e-sin-fecha');
const COMPU = { ancho: 1280, alto: 800, escritorio: true, sinTouch: true };   // pantalla ancha, hover y puntero fino
const tap = (page, sel, compu) => compu ? page.locator(sel).first().click() : page.locator(sel).first().tap();
const rpcs = (page, n) => page.evaluate(x => window.__rpcs.filter(r => r.nombre === x).map(r => r.params), n);
const J = JSON.stringify;
const BAJADA = 'Sin fecha · queda en Snoozeadas hasta que la despiertes';

async function abrirA(page, compu) {
  await page.goto(A.url()); await page.waitForSelector('.hrow', { timeout: 10000 });
  await tap(page, '.hrow', compu); await page.waitForSelector('.htanda', { timeout: 6000 });
  await tap(page, '.htanda', compu); await page.waitForSelector('[data-a="snooze"]', { timeout: 8000 }); await A.sleep(300);
}
// lo que se mide del sheet abierto
const medirSheet = page => page.evaluate(() => {
  const h = document.querySelector('.sw-snz-hoja'), ops = [...h.querySelectorAll('.sw-snz-op')], c = h.querySelector('.sw-snz-compu'), p = h.querySelector('.sw-snz-sinfecha');
  const r = e => e.getBoundingClientRect();
  const ult = ops[ops.length - 1];
  return {
    nOps: ops.length, relojes: ops.every(o => !!o.querySelector('.op-l svg circle')), relojAIzq: ops.every(o => o.querySelector('svg').getBoundingClientRect().left < o.querySelector('.rot').getBoundingClientRect().left),
    compu: !!c, patear: !!p, nombre: p && p.querySelector('.op-t').firstChild.textContent, bajada: p && p.querySelector('.op-s').textContent,
    pelota: !!(p && p.querySelector('svg circle')), fondoP: p && getComputedStyle(p).backgroundColor, fondoC: c && getComputedStyle(c).backgroundColor,
    orden: !!(ult && p && (ult.compareDocumentPosition(p) & 4)) && (!c || ((ult.compareDocumentPosition(c) & 4) && (c.compareDocumentPosition(p) & 4))),
    aireOps: c && ult ? r(c).top - r(ult).bottom : (p && ult ? r(p).top - r(ult).bottom : null), aireCP: c && p ? r(p).top - r(c).bottom : null,
    seps: h.querySelectorAll('.sw-snz-sep').length, texto: h.innerText, ahora: !!h.querySelector('.sw-snz-ahora')
  };
});

(async () => {
  let ok = false;
  try {
    await A.levantar();

    // 1) el sheet en el celu: horas con relojito a la izquierda, y abajo «En la compu» y «Patear» juntas, blancas y sin rótulos
    let { ctx, page } = await A.ctxNuevo(A.escenario('snooze'));
    try {
      await abrirA(page);
      await A.tap(page, '[data-a="snooze"]'); await page.waitForSelector('.sw-snz-op', { timeout: 5000 }); await A.sleep(300);
      const x = await medirSheet(page);
      R.reg('sheet-celu-orden', 'En el celu: las horas primero, después «En la compu» y «Patear»', x.nOps >= 2 && x.compu && x.patear && x.orden, J({ nOps: x.nOps, orden: x.orden }));
      R.reg('sheet-celu-relojes', 'Cada hora lleva su relojito a la izquierda', x.relojes && x.relojAIzq, J({ relojes: x.relojes, izq: x.relojAIzq }));
      R.reg('sheet-celu-juntas', '«En la compu» y «Patear» van juntas, separadas de las horas por más aire que entre ellas', x.aireCP !== null && x.aireCP >= 0 && x.aireCP < x.aireOps, J({ aireOps: x.aireOps, aireCP: x.aireCP }));
      R.reg('sheet-celu-sin-rotulos', 'Sin rótulos de texto: ni «O a una hora» ni «Ahora no»', x.seps === 0 && !/O a una hora|Ahora no/i.test(x.texto) && !x.ahora, J({ seps: x.seps }));
      R.reg('sheet-celu-blancas', '«En la compu» y «Patear» son blancas, sin el celeste', x.fondoC === 'rgb(255, 255, 255)' && x.fondoP === 'rgb(255, 255, 255)', J({ c: x.fondoC, p: x.fondoP }));
      R.reg('sheet-celu-patear', '«Patear» con su zapatilla y pelotita y la bajada «Sin fecha · queda en Snoozeadas hasta que la despiertes»', x.nombre === 'Patear' && x.pelota && x.bajada === BAJADA, J({ n: x.nombre, b: x.bajada, pelota: x.pelota }));
      R.reg('errores-1', 'Sin errores de página ni de consola', page.errores.length === 0 && page.consola.length === 0, page.errores.concat(page.consola).join(' | '));
    } finally { await ctx.close(); }

    // 2) el sheet en la compu: las horas y «Patear»; sin «En la compu», sin rótulos
    ({ ctx, page } = await A.ctxNuevo(A.escenario('snooze'), COMPU));
    try {
      await abrirA(page, true);
      await tap(page, '[data-a="snooze"]', true); await page.waitForSelector('.sw-snz-op', { timeout: 5000 }); await A.sleep(300);
      const x = await medirSheet(page);
      R.reg('sheet-compu', 'En la compu: las horas con relojito y «Patear» abajo, blanca; sin «En la compu», sin rótulos y sin «Ahora no»',
        x.nOps >= 2 && x.relojes && !x.compu && x.patear && x.orden && x.seps === 0 && !/O a una hora|Ahora no/i.test(x.texto) && x.fondoP === 'rgb(255, 255, 255)' && x.nombre === 'Patear' && x.bajada === BAJADA, J(x));
    } finally { await ctx.close(); }

    // 3) Patear: la RPC falla (el sheet sigue abierto con el motivo), después anda; aviso con Deshacer; Snoozeadas; Deshacer despierta
    ({ ctx, page } = await A.ctxNuevo(A.escenario('snooze')));
    try {
      await abrirA(page);
      await A.tap(page, '[data-a="snooze"]'); await page.waitForSelector('.sw-snz-sinfecha', { timeout: 5000 }); await A.sleep(300);
      await page.evaluate(() => { window.__arnes.falla.bm_snoozear_sin_fecha = 'falla de prueba'; });
      await A.tap(page, '.sw-snz-sinfecha'); await A.sleep(600);
      const err = (await page.locator('.sw-snz-err').innerText()).trim();
      const sigue = await page.locator('.sw-snz-hoja').count();
      R.reg('patear-error', 'Si la RPC falla, el sheet sigue abierto con «No se pudo patear: …»', err === 'No se pudo patear: falla de prueba. Probá de nuevo.' && sigue === 1, err);
      await page.evaluate(() => { window.__arnes.falla.bm_snoozear_sin_fecha = null; });
      await A.tap(page, '.sw-snz-sinfecha'); await page.waitForSelector('.snz-toast', { timeout: 5000 }); await A.sleep(700);
      const g = await rpcs(page, 'bm_snoozear_sin_fecha');
      const aviso = (await page.locator('.snz-toast').first().innerText()).replace(/\s+/g, ' ').trim();
      const otras = await page.evaluate(() => ({ envios: window.__envios.length, snz: window.__rpcs.filter(r => r.nombre === 'bm_snoozear' || r.nombre === 'bm_para_compu').length }));
      R.reg('patear', 'Patear llama a bm_snoozear_sin_fecha, sale del mazo y avisa «Snoozeada sin fecha · Deshacer» (sin enviar respuestas)', g.length === 2 && g.every(p => p.p_clave === 'e2e-snz-a') && /^Snoozeada sin fecha\s+Deshacer$/.test(aviso) && otras.envios === 0 && otras.snz === 0, J(g) + ' · ' + aviso + ' · ' + J(otras));
      await A.tap(page, '[data-a="salir"]'); await A.sleep(500);   // del fin del mazo a la lista de la categoría
      await page.locator('[data-home="volver"]').first().tap(); await A.sleep(500);   // y de ahí al home
      const f = await page.evaluate(() => ({ h: window.__home(), cab: (document.querySelector('.hsnz-h .htx') || {}).textContent,
        items: [...document.querySelectorAll('.hsnz-i')].map(i => ({ t: i.querySelector('b').textContent, hs: i.querySelector('.hs').textContent.trim(), btn: i.querySelector('button').textContent.trim() })), texto: document.getElementById('home').innerText }));
      R.reg('snoozeadas-patear', 'La pateada queda en Snoozeadas con «sin fecha», al final, y el encabezado cuenta «1 sin fecha»', f.h.dormidas.length === 2 && f.h.dormidas[1] === 'e2e-snz-a' && f.items[1].hs === 'sin fecha' && f.items[1].btn === 'Despertar ahora' && /vuelve /.test(f.items[0].hs)
        && /^Snoozeadas \(2\)1 sin fecha · la próxima vuelve /.test(f.cab.replace(/\s+/g, ' ').trim()) && !/\b21\d\d\b/.test(f.texto), J(f));
      await page.locator('[data-snz="deshacer"]').first().tap({ timeout: 4000 }).catch(() => {}); await A.sleep(900);
      const d = await rpcs(page, 'bm_despertar');
      R.reg('deshacer', 'Deshacer llama a bm_despertar de la misma botonera', d.length >= 1 && d[d.length - 1].p_clave === 'e2e-snz-a', J(d));
      R.reg('errores-3', 'Sin errores de página ni de consola', page.errores.length === 0 && page.consola.length === 0, page.errores.concat(page.consola).join(' | '));
    } finally { await ctx.close(); }

    // 4) Snoozeadas con dos sin fecha y una con hora: las sin fecha al final (la más vieja primero), sin fecha de 100 años a la vista; Despertar ahora
    ({ ctx, page } = await A.ctxNuevo(A.escenario('sinfecha')));
    try {
      await page.goto(A.url()); await page.waitForSelector('.hrow', { timeout: 10000 }); await A.sleep(500);
      const f = await page.evaluate(() => ({ h: window.__home(), cab: (document.querySelector('.hsnz-h .htx') || {}).textContent,
        items: [...document.querySelectorAll('.hsnz-i')].map(i => ({ t: i.querySelector('b').textContent, hs: i.querySelector('.hs').textContent.trim() })),
        pie: !!document.querySelector('.hsnz-i .hs.sinf svg'), texto: document.getElementById('home').innerText, html: document.getElementById('home').innerHTML }));
      R.reg('snoozeadas-orden', 'Snoozeadas: la de hora primero y las sin fecha al final, la más vieja primero', J(f.h.dormidas) === J(['e2e-sf-d', 'e2e-sf-a', 'e2e-sf-d1']) && /^vuelve /.test(f.items[0].hs) && f.items[1].hs === 'sin fecha' && f.items[2].hs === 'sin fecha' && f.pie, J(f.items));
      R.reg('snoozeadas-cabecera', 'El encabezado dice «2 sin fecha · la próxima vuelve …» y nunca muestra la fecha a 100 años', /^Snoozeadas \(3\)2 sin fecha · la próxima vuelve /.test(f.cab.replace(/\s+/g, ' ').trim()) && !/\b21\d\d\b/.test(f.texto) && !/2126/.test(f.html), f.cab);
      await page.locator('.hsnz-i[data-clave="e2e-sf-a"] [data-home="despertar"]').tap(); await A.sleep(900);
      const d = await rpcs(page, 'bm_despertar');
      const h2 = await page.evaluate(() => window.__home());
      R.reg('despertar-sin-fecha', '«Despertar ahora» de una sin fecha llama a bm_despertar y la botonera vuelve a «Por decidir»', d.length === 1 && d[0].p_clave === 'e2e-sf-a' && !h2.dormidas.includes('e2e-sf-a') && h2.dormidas.length === 2, J({ d, dormidas: h2.dormidas }));
      R.reg('errores-4', 'Sin errores de página ni de consola', page.errores.length === 0 && page.consola.length === 0, page.errores.concat(page.consola).join(' | '));
    } finally { await ctx.close(); }
  } finally { ok = R.fin(); await A.cerrar(); }
  process.exit(ok ? 0 : 1);
})();
