/* E2E de Resultados: lo que dejaron las tareas se lista en Hoy, se lee entero en un lector y el Detalle de la revisión trae el informe.
 * Uso: node tests/e2e-resultados.js */
const A = require('./arnes/arnes');
const R = A.nuevoReporte('e2e-resultados');

(async () => {
  let ok = false;
  try {
    await A.levantar();
    const { ctx, page } = await A.ctxNuevo(A.escenario('resultados'), { tab: 'hoy' });
    try {
      await page.goto(A.url()); await page.waitForSelector('.hoy-sec.res', { timeout: 10000 }); await A.sleep(700);
      const lista = await page.evaluate(() => document.querySelector('.hoy-sec.res').innerText);
      R.reg('lista', 'Hoy lista los 2 resultados, el más nuevo primero, con su resumen de una línea y «sin revisar»', /Resultados · 2/i.test(lista) && /Mercado gastronómico/.test(lista) && /Investigación LLM Wiki/.test(lista) && /El LLM Wiki es un gist de Karpathy/.test(lista) && /sin revisar/.test(lista) && lista.indexOf('Mercado') < lista.indexOf('Investigación'), lista);
      await page.locator('.res-i').nth(1).tap(); await page.waitForSelector('#lector .inf', { timeout: 6000 });
      const lec = await page.evaluate(() => document.getElementById('lector').innerText);
      R.reg('lector', 'El lector muestra el informe completo y las 3 líneas', /INFORME COMPLETO/.test(lec) && /Qué es/.test(lec) && /Fuentes/.test(lec) && /Qué hice/.test(lec) && /Qué te queda mirar/.test(lec), lec);
      const href = await page.locator('#lector .lec-claude').getAttribute('href');
      R.reg('claude', '«Seguir en Claude» abre la sesión de la tarea', href === 'https://claude.ai/code/session_e2e', href);
      const fuente = await page.locator('#lector a.lnk').first().getAttribute('href');
      R.reg('fuente', 'Las URL de las fuentes son links', /gist\.github\.com/.test(fuente || ''), fuente);
      await page.locator('#lector .lec-v').tap(); await A.sleep(200);
      R.reg('cerrar', 'Volver cierra el lector', (await page.locator('#lector').count()) === 0);
      R.reg('errores', 'Sin errores de página ni de consola', page.errores.length === 0 && page.consola.length === 0, page.errores.concat(page.consola).join(' | '));
    } finally { await ctx.close(); }
    ok = true;
  } catch (e) { R.reg('excepcion', 'La prueba corrió sin excepciones', false, String(e && e.stack || e)); }
  finally { ok = R.fin() && ok; await A.cerrar(); }
  process.exit(ok ? 0 : 1);
})();
