// Verificacion de interfaz para la transaccion de la traza integral.
// No usa contadores agregados ni pantallas de carga como prueba: exige que el
// identificador concreto aparezca en la tabla y que el drawer muestre sus datos.
// Credenciales solo desde el entorno; nunca se escriben en la evidencia.

import { createRequire } from 'node:module';
import { readFileSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const here = dirname(fileURLToPath(import.meta.url));
const root = join(here, '..', '..');
const require = createRequire(join(root, 'fraud-detection-frontend', 'package.json'));
const { chromium } = require('playwright');

const email = process.env.ZF_ADMIN_EMAIL;
const password = process.env.ZF_ADMIN_PASSWORD;
if (!email || !password) {
  throw new Error('Faltan ZF_ADMIN_EMAIL / ZF_ADMIN_PASSWORD en el entorno');
}

const recepcion = JSON.parse(readFileSync(join(here, 'traza_04_recepcion.json'), 'utf8'));
const entrada = JSON.parse(readFileSync(join(here, 'traza_03_entrada.json'), 'utf8'));
const transactionId = recepcion.cuerpo?.transactionId;
const correlacion = entrada.entrada?.externalUserId;
if (!transactionId || !correlacion) {
  throw new Error('No hay transactionId/correlacion en la traza; ejecutar primero ejecutar_traza.py');
}

const navegador = await chromium.launch({
  headless: true,
  executablePath: process.env.ZF_CHROME || 'C:/Users/CRIST/AppData/Local/ms-playwright/chromium-1248/chrome-win64/chrome.exe',
  args: ['--no-sandbox'],
});
const contexto = await navegador.newContext({ viewport: { width: 1500, height: 1000 }, deviceScaleFactor: 1 });
const pagina = await contexto.newPage();
const errores = [];
pagina.on('console', (m) => { if (m.type() === 'error') errores.push(m.text().slice(0, 300)); });
pagina.on('pageerror', (e) => errores.push(String(e).slice(0, 300)));

const registro = {
  inicio_utc: new Date().toISOString(),
  transaction_id: transactionId,
  correlacion,
  pasos: [],
  comprobaciones: {},
};

try {
  await pagina.goto('http://localhost:5174/login', { waitUntil: 'networkidle', timeout: 90000 });
  registro.pasos.push({ paso: 'carga_login', url: pagina.url() });

  await pagina.locator('input[name="email"]').fill(email);
  await pagina.locator('input[name="password"]').fill(password);
  await pagina.getByRole('button', { name: /Ingresar al Sistema/i }).click();
  await pagina.waitForURL(/\/dashboard/, { timeout: 90000 });
  await pagina.waitForLoadState('networkidle', { timeout: 90000 });
  registro.comprobaciones.login_redireccion = /\/dashboard/.test(pagina.url());

  // Filtrar por el identificador de correlacion de esta corrida.
  await pagina.goto(
    `http://localhost:5174/transactions?externalUserId=${encodeURIComponent(correlacion)}`,
    { waitUntil: 'networkidle', timeout: 90000 }
  );
  await pagina.waitForLoadState('networkidle', { timeout: 90000 });

  const fila = pagina.getByRole('row').filter({ hasText: transactionId });
  await fila.first().waitFor({ state: 'visible', timeout: 90000 });
  registro.comprobaciones.fila_transaccion_visible = true;
  registro.comprobaciones.id_en_tabla = await fila.first().innerText();
  const textoLista = await pagina.locator('body').innerText();
  registro.comprobaciones.sin_skeleton =
    !/Cargando transacciones/i.test(textoLista) &&
    !/Cargando datos/i.test(textoLista) &&
    textoLista.includes(transactionId);
  await pagina.screenshot({ path: join(here, 'traza_ui_lista.png'), fullPage: true });

  await fila.first().click();
  const dialog = pagina.getByRole('dialog');
  await dialog.waitFor({ state: 'visible', timeout: 90000 });
  await pagina.waitForFunction(
    (tid) => {
      const d = document.querySelector('[role="dialog"]');
      return !!d && d.querySelector('#drawer-title')?.textContent?.trim() === tid;
    },
    transactionId,
    { timeout: 90000 }
  );
  // Esperar a que termine la carga del detalle (no capturar el spinner).
  await pagina.waitForFunction(
    () => {
      const d = document.querySelector('[role="dialog"]');
      if (!d) return false;
      const t = d.textContent || '';
      return !t.includes('Cargando detalles de la transacción');
    },
    null,
    { timeout: 90000 }
  );

  const textoDrawer = (await dialog.innerText()).normalize('NFD').replace(/[\u0300-\u036f]/g, '');
  registro.texto_drawer = textoDrawer.slice(0, 6000);
  registro.comprobaciones.drawer_id_coincide = textoDrawer.includes(transactionId);
  registro.comprobaciones.drawer_banda = /CRITICAL/.test(textoDrawer);
  registro.comprobaciones.drawer_version = textoDrawer.includes('v3.0.0');
  registro.comprobaciones.drawer_alerta = /ALERTA:\s*OPEN/.test(textoDrawer);
  registro.comprobaciones.drawer_score = /Probabilidad de fraude/.test(textoDrawer);
  registro.comprobaciones.drawer_explicabilidad = /Interpretabilidad SHAP/.test(textoDrawer);
  registro.comprobaciones.sin_error_carga = !textoDrawer.includes('Error al cargar detalles');
  registro.comprobaciones.sin_404 = !textoDrawer.includes('Transacción no encontrada');

  await pagina.screenshot({ path: join(here, 'traza_ui_detalle.png'), fullPage: true });
  registro.pasos.push({ paso: 'captura_detalle', archivo: 'traza_ui_detalle.png' });

  registro.token_presente = await pagina.evaluate(() => Boolean(localStorage.getItem('zfe_token')));
  registro.errores_consola = errores;
  registro.todo_verificado = Object.values(registro.comprobaciones).every(Boolean) && errores.length === 0;
} catch (error) {
  registro.error = String(error).slice(0, 1000);
  registro.todo_verificado = false;
  await pagina.screenshot({ path: join(here, 'traza_ui_error.png'), fullPage: true }).catch(() => {});
}

registro.fin_utc = new Date().toISOString();
writeFileSync(join(here, 'traza_ui_verificacion.json'), JSON.stringify(registro, null, 2), 'utf8');
console.log(JSON.stringify({
  transaction_id: transactionId,
  comprobaciones: registro.comprobaciones,
  errores: errores.length,
  todo_verificado: registro.todo_verificado,
  error: registro.error,
}, null, 2));
await navegador.close();
