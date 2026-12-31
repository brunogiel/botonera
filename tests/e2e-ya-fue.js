/* E2E de «Ya fue»: el botón, deslizar hacia abajo y la flecha ↓ dejan la card sin decidir y cerrada (marca 'yf'); la respuesta sale como «N. ya fue · título».
 * Hacia arriba sigue mandando la card al final, a los costados siguen Va y No va, y Deshacer la trae de vuelta.
 * Basado en tests/e2e-ya-esta.js del fork de piotromashov.
 * Uso: NODE_PATH=<carpeta con playwright> node tests/e2e-ya-fue.js
 */
const A = require('./arnes/arnes');
const R = A.nuevoReporte('e2e-ya-fue');
(async () => {
  let ok = false;
  try {
    await A.levantar();
    const marca = (page, k) => page.evaluate(k => (window.__swipe().marcas[k] || {}).m || '', k);
    const arrastrar = async (page, dx, dy) => {
      const b = await page.locator('#sw-card').boundingBox();
      const x = b.x + b.width / 2, y = b.y + b.height / 2;
      await page.mouse.move(x, y); await page.mouse.down();
      for (let i = 1; i <= 10; i++) { await page.mouse.move(x + dx * i / 10, y + dy * i / 10); await A.sleep(16); }
      await page.mouse.up(); await A.sleep(500);
    };
    const caso = async (nombre, texto, gesto, esperada) => {
      const { ctx, page } = await A.ctxNuevo(A.escenario('card'));
      try {
        await A.entrarAlMazo(page);
        await gesto(page); await A.libre(page);
        const m = await marca(page, 'e2e-card|1');
        R.reg(nombre, texto, m === esperada && page.errores.length === 0, 'marca: ' + JSON.stringify(m) + ' ' + page.errores.join(' | '));
      } finally { await ctx.close(); }
    };
    await caso('boton', 'El botón «Ya fue» cierra la card sin decidir', p => A.tap(p, '[data-a="yafue"]'), 'yf');
    await caso('abajo', 'Deslizar hacia abajo = Ya fue', p => arrastrar(p, 0, 260), 'yf');
    await caso('flecha', 'La flecha ↓ = Ya fue', p => p.keyboard.press('ArrowDown'), 'yf');
    await caso('arriba', 'Deslizar hacia arriba no marca: la deja para el final', p => arrastrar(p, 0, -260), '');
    await caso('derecha', 'Deslizar a la derecha sigue siendo Va', p => arrastrar(p, 260, 20), 'go');
    await caso('izquierda', 'Deslizar a la izquierda sigue siendo No va', p => arrastrar(p, -260, 20), 'no');
    await caso('corto', 'Un arrastre corto hacia abajo no marca nada', p => arrastrar(p, 0, 24), '');
    await caso('deshacer', 'Deshacer la trae de vuelta sin marca', async p => { await p.keyboard.press('ArrowDown'); await A.libre(p); await A.tap(p, '[data-a="deshacer"]'); }, '');
    // la línea que recibe la sesión
    const { ctx, page } = await A.ctxNuevo(A.escenario('card'));
    try {
      await A.entrarAlMazo(page);
      await page.keyboard.press('ArrowDown'); await A.libre(page);
      const txt = await A.enviar(page);
      const l = String(typeof txt === 'string' ? txt : JSON.stringify(txt)).split(/\n|\\n/).find(x => x.startsWith('1. ')) || '';
      R.reg('respuesta', 'La respuesta dice «1. ya fue · título», sin acción', /^1\. ya fue · /.test(l) && !/ → /.test(l), l);
    } finally { await ctx.close(); }
  } finally { ok = R.fin(); await A.cerrar(); }
  process.exit(ok ? 0 : 1);
})();
