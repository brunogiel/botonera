/* E2E de la card crítica (`critica`: lista de motivos): borde rojo y franja con fuego y motivo en el mazo, el Detalle y la lista,
 * en celu y en compu. Una card sin el campo sale igual que antes, y un valor raro nunca rompe la card.
 * Uso: node tests/e2e-critica.js   (CAPTURAS=<carpeta> guarda además las capturas)
 */
const path = require('path');
const A = require('./arnes/arnes');
const R = A.nuevoReporte('e2e-critica');
const CELU = { ancho: 390, alto: 844 }, COMPU = { ancho: 1280, alto: 860, escritorio: true };
const mazo = campos => { const fx = A.escenario('vacio');
  fx.filas = [A.fila('e2e-critica', 'Mazo de prueba', [A.card(1, 'Subir el presupuesto de la campaña', Object.assign({ antecedentes: ['Se agotó tres días seguidos.'] }, campos)), A.card(2, 'Una card cualquiera')])]; return fx; };
const foto = async (page, n) => { if (process.env.CAPTURAS) await page.screenshot({ path: path.join(process.env.CAPTURAS, n + '.png') }); };
const estado = (page, sel) => page.evaluate(s => {
  const c = document.querySelector(s), b = c.querySelectorAll('.crit-banda'), cs = getComputedStyle(c), r = c.getBoundingClientRect();
  return { crit: c.classList.contains('crit'), bandas: b.length, texto: b[0] ? b[0].innerText.replace(/\s+/g, ' ').trim() : null, fuego: !!(b[0] && b[0].querySelector('svg')),
    ojo: !!c.querySelector('.ac-tag.danger'), borde: cs.borderTopColor + ' ' + cs.borderTopWidth,
    dentro: !b[0] || (b[0].getBoundingClientRect().right <= r.right + .5 && b[0].scrollWidth <= b[0].clientWidth && c.scrollWidth <= c.clientWidth) };
}, sel);
const ROJO = 'rgb(200, 16, 46) 4px', NORMAL = 'rgb(28, 27, 27) 2px';
const limpio = p => p.errores.length === 0 && p.consola.length === 0;
async function abrir(campos, tam) { const x = await A.ctxNuevo(mazo(campos), tam || CELU); await A.entrarAlMazo(x.page); return x; }

(async () => {
  let ok = false;
  try {
    await A.levantar();
    for (const [modo, tam] of [['celu', CELU], ['compu', COMPU]]) {
      const { ctx, page } = await abrir({ critica: ['plata', 'base'], accent: 'danger' }, tam);
      const a = await estado(page, '#sw-card'); await foto(page, modo + '-critica');
      R.reg(modo + '-mazo', 'Franja con fuego y los dos motivos, borde rojo y sin «ojo»', a.crit && a.bandas === 1 && a.fuego && a.texto === 'Crítica · mueve plata · cambia la lógica de la base' && !a.ojo && a.borde === ROJO && a.dentro, JSON.stringify(a));
      await page.locator('#sw-card h2').click(); await page.waitForSelector('.sw-dcard', { timeout: 5000 }); await A.sleep(300);
      const d = await estado(page, '.sw-dcard'); await foto(page, modo + '-detalle');
      R.reg(modo + '-detalle', 'El Detalle lleva la misma franja, una sola vez y sin desbordar', d.crit && d.bandas === 1 && d.texto === a.texto && d.borde === ROJO && d.dentro, JSON.stringify(d));
      R.reg(modo + '-errores', 'Sin pageerror ni console.error', limpio(page), page.errores.concat(page.consola).join(' | '));
      await ctx.close();
      const v = await abrir({ accent: 'danger' }, tam), s = await estado(v.page, '#sw-card'); await foto(v.page, modo + '-sin-campo');
      R.reg(modo + '-sin-campo', 'Sin el campo la card sale como antes, con su «ojo»', !s.crit && s.bandas === 0 && s.ojo && s.borde === NORMAL && limpio(v.page), JSON.stringify(s));
      await v.ctx.close();
    }
    {   // la lista: la crítica lleva la franja y la otra no
      const { ctx, page } = await A.ctxNuevo(mazo({ critica: ['rumbo'] }), CELU);
      await page.goto(A.url()); await page.waitForSelector('.hrow', { timeout: 10000 }); await page.tap('.hrow');
      await page.waitForSelector('[data-a="lista"]', { timeout: 8000 }); await A.sleep(300); await A.tap(page, '[data-a="lista"]');
      await page.waitForSelector('.sw-lcard', { timeout: 5000 }); await A.sleep(300);
      const l = await estado(page, '.sw-lcard'), todas = await page.locator('.sw-lcard .crit-banda').count(); await foto(page, 'celu-lista');
      R.reg('lista', 'En la lista solo la card crítica lleva la franja', l.crit && l.texto === 'Crítica · cambia el rumbo' && l.dentro && todas === 1 && limpio(page), JSON.stringify(l));
      await ctx.close();
    }
    const bordes = [
      ['desconocido', 'Un motivo que la web no conoce deja «Crítica» sola', { critica: ['motivo_futuro'] }, e => e.crit && e.texto === 'Crítica'],
      ['vacia', 'Lista vacía: card normal', { critica: [] }, e => !e.crit && e.bandas === 0 && e.borde === NORMAL],
      ['texto-suelto', 'Un texto en vez de lista: card normal', { critica: 'plata' }, e => !e.crit && e.bandas === 0 && e.borde === NORMAL],
      ['seis', 'Los seis motivos juntos entran en la franja', { critica: ['plata', 'rumbo', 'compromete', 'sinvuelta', 'base', 'clientes'] }, e => e.crit && e.dentro && /compromete hacia afuera/.test(e.texto)]];
    for (const [caso, titulo, campos, pasa] of bordes) {
      const { ctx, page } = await abrir(campos), e = await estado(page, '#sw-card');
      R.reg(caso, titulo, pasa(e) && limpio(page), JSON.stringify(e)); await ctx.close();
    }
    {   // se decide igual que cualquier otra y la respuesta no cambia de forma
      const { ctx, page } = await abrir({ critica: ['sinvuelta'] });
      await A.tap(page, '[data-a="go"]'); await A.libre(page); await A.tap(page, '[data-a="no"]'); await A.libre(page);
      const resp = await A.enviar(page);
      R.reg('respuesta', 'La respuesta sale con la forma de siempre', /^1\. va · Subir el presupuesto/m.test(resp) && /^2\. no va · /m.test(resp) && !/cr[ií]tica ·/i.test(resp), resp);
      await ctx.close();
    }
  } catch (e) { R.reg('corrida', 'La prueba llegó al final', false, String(e.stack || e)); } finally { ok = R.fin(); await A.cerrar(); }
  process.exit(ok ? 0 : 1);
})();
