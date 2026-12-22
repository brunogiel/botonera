/* E2E del informe en Sesiones: una tarea del bot que ya terminó queda en «Hechas hoy» y su informe se lee con «Ver el informe».
 * Uso: node tests/e2e-informe.js */
const A = require('./arnes/arnes');
const R = A.nuevoReporte('e2e-informe');

(async () => {
  let ok = false;
  try {
    await A.levantar();
    const { ctx, page } = await A.ctxNuevo(A.escenario('informe'), {});
    try {
      await page.goto(A.url()); await page.waitForSelector('#tabs', { timeout: 10000 }); await A.sleep(600);
      await page.evaluate(() => window.__pestanas.ir('sesiones')); await A.sleep(800);
      const tx = await page.evaluate(() => document.getElementById('home').innerText);
      R.reg('hecha-hoy', 'La tarea del bot terminada hoy está en «Hechas hoy» como Hecha', /HECHAS HOY/i.test(tx) && /Juguetes de Navidad[\s\S]*Hecha/.test(tx), tx);
      R.reg('vieja-no', 'La de hace dos días no está en «Hechas hoy» (va al archivo)', !/Guía vieja de Hermes/.test(tx.split(/ARCHIVO/i)[0].split(/HECHAS HOY/i)[1] || ''), tx);
      await page.locator('.hfin', { hasText: 'Juguetes de Navidad' }).first().tap(); await A.sleep(300);
      R.reg('boton', 'Abrir la fila ofrece «Ver el informe»', (await page.locator('[data-home="res-abrir"]').count()) === 1);
      await page.locator('[data-home="res-abrir"]').tap(); await page.waitForSelector('#lector .inf', { timeout: 6000 });
      const lec = await page.evaluate(() => document.getElementById('lector').innerText);
      R.reg('lector', 'El lector muestra el informe completo', /Los más vendidos/.test(lec) && /Fuentes/.test(lec) && /Qué hice/.test(lec), lec);
      const href = await page.locator('#lector .lec-claude').getAttribute('href');
      R.reg('claude', '«Seguir en Claude» abre la sesión de la tarea', href === 'https://claude.ai/code/session_e2e', href);
      await page.locator('#lector .lec-v').tap(); await A.sleep(200);
      R.reg('cerrar', 'Volver cierra el lector', (await page.locator('#lector').count()) === 0);
      R.reg('errores', 'Sin errores de página ni de consola', page.errores.length === 0 && page.consola.length === 0, page.errores.concat(page.consola).join(' | '));
    } finally { await ctx.close(); }
    ok = true;
  } catch (e) { R.reg('excepcion', 'La prueba corrió sin excepciones', false, String(e && e.stack || e)); }
  finally { ok = R.fin() && ok; await A.cerrar(); }
  process.exit(ok ? 0 : 1);
})();
