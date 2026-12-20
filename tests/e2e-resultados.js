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
      // la pestaña Resultados: todo, buscador y filtro
      await page.evaluate(() => window.__pestanas.ir('resultados')); await page.waitForSelector('#res-q', { timeout: 6000 }); await A.sleep(500);
      let tx = await page.evaluate(() => document.getElementById('home').innerText);
      R.reg('pestana', 'La pestaña lista los 2 resultados agrupados por día', /Resultados · 2/i.test(tx) && /Mercado gastronómico/.test(tx) && /Investigación LLM Wiki/.test(tx) && /hoy/i.test(tx), tx);
      await page.fill('#res-q', 'gist'); await A.sleep(200);
      tx = await page.evaluate(() => document.getElementById('res-lista').innerText);
      R.reg('buscar', 'Buscar «gist» (está en el informe, no en el título) encuentra los resultados', /Mercado/.test(tx) && /Investigación/.test(tx), tx);
      await page.fill('#res-q', 'zzz'); await A.sleep(200);
      tx = await page.evaluate(() => document.getElementById('res-lista').innerText);
      R.reg('sin-coincidencia', 'Una búsqueda sin resultados dice «Nada coincide»', /Nada coincide/.test(tx), tx);
      await page.fill('#res-q', ''); await A.sleep(100);
      await page.locator('.res-c[data-f="pend"]').tap(); await A.sleep(300);
      tx = await page.evaluate(() => document.getElementById('res-lista').innerText);
      R.reg('sin-revisar', 'El filtro «Sin revisar» deja solo el que está abierto', /Mercado/.test(tx) && !/Investigación/.test(tx), tx);
      await page.locator('.res-i').first().tap(); await page.waitForSelector('#lector .inf', { timeout: 6000 });
      R.reg('abre-desde-pestana', 'Tocar uno abre el lector', (await page.locator('#lector').count()) === 1);
      await page.locator('#lector .lec-v').tap(); await A.sleep(200);
      await page.evaluate(() => window.__pestanas.ir('hoy')); await A.sleep(500);
      await page.locator('.res-i').nth(1).tap(); await page.waitForSelector('#lector .inf', { timeout: 6000 });
      const lec = await page.evaluate(() => document.getElementById('lector').innerText);
      R.reg('lector', 'El lector muestra el informe completo y las 3 líneas', /INFORME COMPLETO/.test(lec) && /Qué es/.test(lec) && /Fuentes/.test(lec) && /Qué hice/.test(lec) && /Qué te queda mirar/.test(lec), lec);
      const href = await page.locator('#lector .lec-claude').getAttribute('href');
      R.reg('claude', '«Seguir en Claude» abre la sesión de la tarea', href === 'https://claude.ai/code/session_e2e', href);
      const fuente = await page.locator('#lector a.lnk').first().getAttribute('href');
      R.reg('fuente', 'Las URL de las fuentes son links', /gist\.github\.com/.test(fuente || ''), fuente);
      await page.locator('#lector .lec-v').tap(); await A.sleep(200);
      // marcar revisado desde el lector (el resultado de «Mercado gastronómico» está abierto)
      await page.locator('.res-i').first().tap(); await page.waitForSelector('#lector .lec-ok', { timeout: 6000 });
      await page.locator('#lector .lec-ok').tap(); await page.waitForSelector('#lector .lec-hecho', { timeout: 8000 });
      const hecho = await page.evaluate(() => document.querySelector('#lector .lec-hecho').innerText);
      const envios = await page.evaluate(() => window.__envios.map(e => ({ clave: e.p_clave, r: e.p_respuesta })));
      R.reg('marcar', 'Marcar revisado manda bm_decidir_pin con «revisado» y el lector queda en «Revisado ✓»', /Revisado/.test(hecho) && envios.length === 1 && envios[0].clave === 'bot-tarea-t2-r1' && /revisado/.test(envios[0].r), JSON.stringify({ hecho, envios }));
      await page.locator('#lector .lec-v').tap(); await A.sleep(600);
      const tras = await page.evaluate(() => document.querySelector('.hoy-sec.res') ? document.querySelector('.hoy-sec.res').innerText : '');
      R.reg('lista-actualiza', 'Después de revisarlo ya no figura «sin revisar»', !/sin revisar/.test(tras), tras);
      await page.locator('.res-i').first().tap(); await page.waitForSelector('#lector .inf', { timeout: 6000 }); await A.sleep(200);
      await page.locator('#lector .lec-v').tap(); await A.sleep(200);
      R.reg('cerrar', 'Volver cierra el lector', (await page.locator('#lector').count()) === 0);
      R.reg('errores', 'Sin errores de página ni de consola', page.errores.length === 0 && page.consola.length === 0, page.errores.concat(page.consola).join(' | '));
    } finally { await ctx.close(); }
    ok = true;
  } catch (e) { R.reg('excepcion', 'La prueba corrió sin excepciones', false, String(e && e.stack || e)); }
  finally { ok = R.fin() && ok; await A.cerrar(); }
  process.exit(ok ? 0 : 1);
})();
