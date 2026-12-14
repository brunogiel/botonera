/* E2E de «Ya está hecho»: el botón, el swipe hacia abajo y la flecha ↓ marcan 'yh'; arriba sigue pasando la card al final.
 * Uso: NODE_PATH=<carpeta con playwright> node tests/e2e-ya-esta.js
 */
const A = require('./arnes/arnes');
const R = A.nuevoReporte('e2e-ya-esta');
(async () => {
  let ok = false;
  try {
    await A.levantar();
    const marca = (page, k) => page.evaluate(k => (window.__swipe().marcas[k] || {}).m || '', k);
    const caso = async (nombre, texto, gesto) => {
      const { ctx, page } = await A.ctxNuevo(A.escenario('card'));
      try {
        await A.entrarAlMazo(page);
        await gesto(page); await A.libre(page);
        const m = await marca(page, 'e2e-card|1');
        R.reg(nombre, texto, m === 'yh', 'marca: ' + JSON.stringify(m));
      } finally { await ctx.close(); }
    };
    const arrastrar = async (page, dy) => {
      const b = await page.locator('#sw-card').boundingBox();
      const x = b.x + b.width / 2, y = b.y + 60;
      await page.mouse.move(x, y); await page.mouse.down();
      for (let i = 1; i <= 10; i++) { await page.mouse.move(x, y + dy * i / 10); await A.sleep(16); }
      await page.mouse.up(); await A.sleep(500);
    };
    await caso('boton', 'El botón «Ya está» marca la card como hecha', p => A.tap(p, '[data-a="hecho"]'));
    await caso('swipe', 'Deslizar hacia abajo marca la card como hecha', p => arrastrar(p, 260));
    await caso('flecha', 'La flecha abajo marca la card como hecha', p => p.keyboard.press('ArrowDown'));
    const { ctx, page } = await A.ctxNuevo(A.escenario('card'));
    try {
      await A.entrarAlMazo(page);
      await arrastrar(page, -260); await A.libre(page);
      const m = await marca(page, 'e2e-card|1');
      R.reg('arriba', 'Deslizar hacia arriba no marca: deja la card para el final', m === '', 'marca: ' + JSON.stringify(m));
    } finally { await ctx.close(); }
  } finally { ok = R.fin(); await A.cerrar(); }
  process.exit(ok ? 0 : 1);
})();
