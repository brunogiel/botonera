/* E2E de «guardar para la compu»: la opción «En la compu» del sheet «¿Cuándo vuelve?» (solo en el celu), cómo queda la botonera
 * guardada en Snoozeadas (con «Verla acá»), la marca chica en su categoría y el chip en la compu, la marca de las que vuelven
 * del snooze, y que enviar la deja de guardar.
 * Uso: NODE_PATH=<carpeta con playwright> node tests/e2e-para-la-compu.js
 */
const A = require('./arnes/arnes');
const R = A.nuevoReporte('e2e-para-la-compu');
const COMPU = { ancho: 1280, alto: 800, escritorio: true, sinTouch: true };   // pantalla ancha, hover y puntero fino
const tap = (page, sel, compu) => compu ? page.locator(sel).first().click() : page.locator(sel).first().tap();
const rpcs = (page, n) => page.evaluate(x => window.__rpcs.filter(r => r.nombre === x).map(r => r.params), n);
const J = JSON.stringify;

// home -> botonera A -> card negra de contexto
async function abrirA(page, selTanda, compu) {
  await page.goto(A.url()); await page.waitForSelector('.hrow', { timeout: 10000 });
  await tap(page, '.hrow', compu); await page.waitForSelector('.htanda', { timeout: 6000 });
  await tap(page, '.htanda', compu); await page.waitForSelector('[data-a="snooze"]', { timeout: 8000 }); await A.sleep(300);
}
// home -> fila de la categoría -> (lista de tandas si hay 2 o más) -> esa botonera
async function abrirDesdeCat(page, cat, clave, compu) {
  await tap(page, `.hrow[data-cat="${cat}"]`, compu);
  await page.waitForSelector('.htanda, [data-a="empezar"]', { timeout: 8000 }); await A.sleep(300);
  if (await page.locator(`.htanda[data-clave="${clave}"]`).count()) await tap(page, `.htanda[data-clave="${clave}"]`, compu);
  await page.waitForSelector('[data-a="empezar"]', { timeout: 8000 }); await A.sleep(500);
}
// del mazo al home: salir y, si quedó en la lista de la categoría, volver
async function alHome(page, compu) {
  const sal = page.locator('[data-a="salir"]'); if (await sal.count()) { await tap(page, '[data-a="salir"]', compu); await A.sleep(700); }
  const vol = page.locator('[data-home="volver"]'); if (await vol.count()) { await tap(page, '[data-home="volver"]', compu); await A.sleep(700); }
  await page.waitForSelector('.hrows', { timeout: 6000 });
}
const marcas = (page, cat) => page.evaluate(c => { const r = document.querySelector(`.hrow[data-cat="${c}"]`); return r ? [...r.querySelectorAll('.hlap')].map(m => (m.classList.contains('snz') ? 'snz:' : 'lap:') + m.textContent.trim()) : null; }, cat);

(async () => {
  let ok = false;
  try {
    await A.levantar();

    // 1) el sheet en el celu: las horas arriba y «En la compu» abajo, blanca, sin rótulos de texto
    let { ctx, page } = await A.ctxNuevo(A.escenario('snooze'));
    try {
      await abrirA(page);
      await A.tap(page, '[data-a="snooze"]'); await page.waitForSelector('.sw-snz-op', { timeout: 5000 }); await A.sleep(300);
      const x = await page.evaluate(() => {
        const h = document.querySelector('.sw-snz-hoja'), c = h.querySelector('.sw-snz-compu'), op = [...h.querySelectorAll('.sw-snz-op')].pop();
        return { hay: !!c, laptop: !!(c && c.querySelector('svg rect')), baja: c && c.querySelector('.op-s').textContent, sep: h.querySelectorAll('.sw-snz-sep').length, fondo: c && getComputedStyle(c).backgroundColor,
          orden: !!(c && op && (op.compareDocumentPosition(c) & 4)), rotulo: /O a una hora/.test(h.innerText) };
      });
      R.reg('sheet-celu', 'En el celu el sheet trae las horas arriba y «En la compu» (laptop y bajada) abajo, blanca y sin rótulo «O a una hora»', x.hay && x.laptop && x.orden && x.sep === 0 && !x.rotulo && x.fondo === 'rgb(255, 255, 255)' && x.baja === 'Vuelve sola cuando abras la compu', J(x));
      R.reg('errores-1', 'Sin errores de página ni de consola', page.errores.length === 0 && page.consola.length === 0, page.errores.concat(page.consola).join(' | '));
    } finally { await ctx.close(); }

    // 2) el sheet en la compu: sin «En la compu» ni rótulo
    ({ ctx, page } = await A.ctxNuevo(A.escenario('snooze'), COMPU));
    try {
      await abrirA(page, null, true);
      await tap(page, '[data-a="snooze"]', true); await page.waitForSelector('.sw-snz-op', { timeout: 5000 }); await A.sleep(300);
      const x = await page.evaluate(() => ({ compu: document.querySelectorAll('.sw-snz-compu').length, sep: document.querySelectorAll('.sw-snz-sep').length, horas: document.querySelectorAll('.sw-snz-op').length }));
      R.reg('sheet-compu', 'En la compu el sheet no ofrece «En la compu» ni rótulos, y trae sus horas', x.compu === 0 && x.sep === 0 && x.horas >= 1, J(x));
    } finally { await ctx.close(); }

    // 3) guardar desde el celu: RPC, aviso con Deshacer, primera en Snoozeadas con laptop y «Verla acá»; Deshacer despierta
    ({ ctx, page } = await A.ctxNuevo(A.escenario('snooze')));
    try {
      await abrirA(page);
      await A.tap(page, '[data-a="snooze"]'); await page.waitForSelector('.sw-snz-compu', { timeout: 5000 }); await A.sleep(300);
      await page.evaluate(() => { window.__arnes.falla.bm_para_compu = 'falla de prueba'; });
      await A.tap(page, '.sw-snz-compu'); await A.sleep(600);
      const err = (await page.locator('.sw-snz-err').innerText()).trim();
      const sigue = await page.locator('.sw-snz-hoja').count();
      R.reg('guardar-error', 'Si la RPC falla, el sheet sigue abierto con «No se pudo guardar: …»', err === 'No se pudo guardar: falla de prueba. Probá de nuevo.' && sigue === 1, err);
      await page.evaluate(() => { window.__arnes.falla.bm_para_compu = null; });
      await A.tap(page, '.sw-snz-compu'); await page.waitForSelector('.snz-toast', { timeout: 5000 }); await A.sleep(700);
      const g = await rpcs(page, 'bm_para_compu');
      const aviso = (await page.locator('.snz-toast').first().innerText()).replace(/\s+/g, ' ').trim();
      R.reg('guardar', 'Elegir «En la compu» llama a bm_para_compu y avisa «Guardada para la compu · Deshacer»', g.length === 2 && g.every(p => p.p_clave === 'e2e-snz-a') && /^Guardada para la compu\s+Deshacer$/.test(aviso), J(g) + ' · ' + aviso);
      await A.tap(page, '[data-a="salir"]'); await A.sleep(500);   // del fin del mazo a la lista de la categoría
      await page.locator('[data-home="volver"]').first().tap(); await A.sleep(500);   // y de ahí al home
      const f = await page.evaluate(() => ({ h: window.__home(), cab: (document.querySelector('.hsnz-h .htx') || {}).textContent,
        items: [...document.querySelectorAll('.hsnz-i')].map(i => ({ compu: i.classList.contains('compu'), t: i.querySelector('b').textContent, lap: !!i.querySelector('.hs.lap svg rect'), hs: i.querySelector('.hs').textContent.trim(), btn: i.querySelector('button').textContent.trim() })),
        fila: document.querySelectorAll('.hcompu').length }));
      R.reg('snoozeadas-celu', 'En el celu la guardada no cuenta en «Por decidir» y va primera en Snoozeadas con laptop, «para la compu» y «Verla acá»', f.h.dormidas[0] === 'e2e-snz-a' && f.h.dormidas.length === 2 && f.items[0].compu && f.items[0].lap && f.items[0].hs === 'para la compu' && f.items[0].btn === 'Verla acá' &&
        !f.items[1].compu && f.items[1].btn === 'Despertar ahora' && /^Snoozeadas \(2\)1 para la compu · la próxima vuelve /.test(f.cab.replace(/\s+/g, ' ').trim()) && f.fila === 0, J(f));
      await page.locator('[data-snz="deshacer"]').first().tap({ timeout: 4000 }).catch(() => {}); await A.sleep(900);
      const d = await rpcs(page, 'bm_despertar');
      R.reg('deshacer', 'Deshacer llama a bm_despertar de la misma botonera', d.length >= 1 && d[d.length - 1].p_clave === 'e2e-snz-a', J(d));
      R.reg('errores-3', 'Sin errores de página ni de consola', page.errores.length === 0 && page.consola.length === 0, page.errores.concat(page.consola).join(' | '));
    } finally { await ctx.close(); }

    // 4) «Verla acá»: abre el mazo sin RPC de escritura y, al salir sin enviar, vuelve a Snoozeadas
    ({ ctx, page } = await A.ctxNuevo(A.escenario('compu')));
    try {
      await page.goto(A.url()); await page.waitForSelector('.hrow', { timeout: 10000 }); await A.sleep(500);
      const h0 = await page.evaluate(() => window.__home());
      R.reg('celu-no-cuenta', 'En el celu las guardadas no cuentan en «Por decidir» (solo B) y no hay fila «Para la compu»', h0.pend === 2 && h0.dormidas.length === 3 && h0.dormidas[0] === 'e2e-compu-a' && h0.dormidas[1] === 'e2e-compu-d1' && (await page.locator('.hcompu').count()) === 0, J(h0.dormidas));
      await page.locator('[data-home="compu-ver"]').first().tap();
      await page.waitForSelector('[data-a="empezar"], [data-a="snooze"]', { timeout: 8000 }); await A.sleep(600);
      const s = await page.evaluate(() => JSON.parse(JSON.stringify(window.__swipe())));
      const esc = await page.evaluate(() => window.__rpcs.filter(r => /^(bm_snoozear|bm_despertar|bm_para_compu|bm_decidir_pin)$/.test(r.nombre)).length);
      await page.evaluate(() => window.__cargarLista()); await A.sleep(700);
      const sigue = await page.evaluate(() => !!window.__swipe());
      R.reg('verla-aca', '«Verla acá» abre el mazo de esa botonera sin ninguna RPC de escritura, y una bm_lista no lo cierra', s && s.ctx.clave === 'e2e-compu-a' && esc === 0 && sigue, J({ clave: s && s.ctx.clave, esc, sigue }));
      const chip = (await page.locator('.chip-lap').first().innerText().catch(() => '')).replace(/\s+/g, ' ').trim();
      R.reg('chip-celu', 'La card negra lleva el chip «Guardada para la compu · hace N»', /^Guardada para la compu · hace \d+ (min|h)$/.test(chip), chip);
      await A.tap(page, '[data-a="salir"]'); await page.waitForSelector('.hsnz', { timeout: 5000 }); await A.sleep(700);
      const h1 = await page.evaluate(() => ({ h: window.__home(), snz: document.querySelectorAll('.hsnz-i.compu').length }));
      R.reg('verla-aca-sale', 'Al salir sin enviar, la botonera vuelve a Snoozeadas', h1.h.pend === 2 && h1.snz === 2, J(h1.h.dormidas));
      R.reg('errores-4', 'Sin errores de página ni de consola', page.errores.length === 0 && page.consola.length === 0, page.errores.concat(page.consola).join(' | '));
    } finally { await ctx.close(); }

    // 5) la compu: la guardada no duerme y vuelve a su categoría con una marca chica (sin fila ni mazo aparte), chip; una que volvió
    //    del snooze lleva su propia marca; enviar la deja de guardar
    const E5 = A.escenario('compu');
    E5.filas.push(A.fila('e2e-compu-w', 'Botonera que volvió', A.cards('w', 1), { cat: 'casa', created_at: A.iso(5 * 3600e3), snooze_hasta: A.iso(3 * 3600e3) }));
    ({ ctx, page } = await A.ctxNuevo(E5, COMPU));
    try {
      await page.goto(A.url()); await page.waitForSelector('.hrow', { timeout: 10000 }); await A.sleep(600);
      const h = await page.evaluate(() => ({ esC: window.__esCompu(), h: window.__home(), snz: document.querySelectorAll('.hsnz-i.compu').length, fila: document.querySelectorAll('.hcompu').length,
        txt: [...document.querySelectorAll('.hrow b')].map(b => b.textContent) }));
      const mt = await marcas(page, 'trabajo'), mc = await marcas(page, 'casa');
      R.reg('compu-categoria', 'En la compu no hay fila «Para la compu»: las guardadas cuentan en «Por decidir», no están en Snoozeadas y su categoría dice «2 para la compu»',
        h.esC && h.fila === 0 && !h.txt.some(t => /Para la compu/.test(t)) && h.h.pend === 8 && h.snz === 0 && h.h.dormidas.length === 1 && J(mt) === J(['lap:2 para la compu']), J({ h, mt }));
      R.reg('volvio-categoria', 'La categoría de una que volvió del snooze dice «1 volvió del snooze» con el reloj', J(mc) === J(['snz:1 volvió del snooze']), J(mc));
      await tap(page, '.hrow[data-cat="trabajo"]', true); await page.waitForSelector('.htanda', { timeout: 6000 }); await A.sleep(400);
      const lt = await page.evaluate(() => [...document.querySelectorAll('.htanda')].map(t => t.dataset.clave + ':' + [...t.querySelectorAll('.hlap')].map(m => m.textContent.trim()).join('+')));
      R.reg('compu-lista', 'En la lista de la categoría, A y D1 llevan «para la compu» y B no', lt.includes('e2e-compu-a:para la compu') && lt.includes('e2e-compu-d1:para la compu') && lt.includes('e2e-compu-b:'), J(lt));
      await tap(page, '.htanda[data-clave="e2e-compu-a"]', true); await page.waitForSelector('[data-a="empezar"]', { timeout: 8000 }); await A.sleep(600);
      const chip = (await page.locator('.chip-lap').first().innerText()).replace(/\s+/g, ' ').trim();
      R.reg('compu-chip', 'La card negra de una guardada lleva el chip «Guardada para la compu · hace N»', /^Guardada para la compu · hace \d+ (min|h)$/.test(chip), chip);
      // decidir y enviar A (3 cards) desde la compu
      await tap(page, '[data-a="empezar"]', true); await A.sleep(500);
      for (let i = 0; i < 3; i++) { await tap(page, '[data-a="go"]', true); await A.sleep(600); }
      await page.waitForSelector('[data-a="terminar"], [data-a="enviar"]', { timeout: 6000, state: 'attached' }).catch(() => {});
      await A.sleep(300);
      await tap(page, (await page.locator('[data-a="terminar"]').count()) ? '[data-a="terminar"]' : '[data-a="enviar"]', true);
      await page.waitForFunction(() => window.__envios && window.__envios.length > 0, null, { timeout: 8000 }); await A.sleep(900);
      const env = await page.evaluate(() => window.__envios.map(e => e.p_clave));
      await alHome(page, true);
      const q = await page.evaluate(() => ({ h: window.__home(), snz: document.querySelectorAll('.hsnz-i.compu').length }));
      const mt2 = await marcas(page, 'trabajo');
      R.reg('compu-enviar', 'Enviar una guardada llama a bm_decidir_pin y deja de estar guardada: la categoría baja a «1 para la compu»', env.length === 1 && env[0] === 'e2e-compu-a' && J(mt2) === J(['lap:1 para la compu']) && q.snz === 0 && !q.h.dormidas.includes('e2e-compu-a'), J({ env, mt2 }));
      // la que volvió del snooze: el chip del reloj en su card negra
      await abrirDesdeCat(page, 'casa', 'e2e-compu-w', true);
      const chipW = (await page.locator('.chip-lap.snz').first().innerText().catch(() => '')).replace(/\s+/g, ' ').trim();
      R.reg('volvio-chip', 'La card negra de una que volvió del snooze lleva el chip «Volvió del snooze · hace N»', /^Volvió del snooze · hace \d+ (min|h)$/.test(chipW), chipW);
      await alHome(page, true);
      R.reg('errores-5', 'Sin errores de página ni de consola', page.errores.length === 0 && page.consola.length === 0, page.errores.concat(page.consola).join(' | '));
      // achicar la ventana a un ancho de celu: la guardada vuelve a dormir y su marca se va; la del snooze queda
      await page.setViewportSize({ width: 700, height: 800 }); await A.sleep(900);
      const c = await page.evaluate(() => ({ esC: window.__esCompu(), snz: document.querySelectorAll('.hsnz-i.compu').length, lap: document.querySelectorAll('.hrow .hlap:not(.snz)').length, reloj: document.querySelectorAll('.hrow .hlap.snz').length }));
      R.reg('corte-compu', 'Achicada a 700 px la guardada vuelve a Snoozeadas, su marca se va y la del snooze queda', !c.esC && c.snz === 1 && c.lap === 0 && c.reloj === 1, J(c));
    } finally { await ctx.close(); }
  } finally { ok = R.fin(); await A.cerrar(); }
  process.exit(ok ? 0 : 1);
})();
