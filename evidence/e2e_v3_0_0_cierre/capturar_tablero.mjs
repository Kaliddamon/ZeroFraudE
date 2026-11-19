// Captura del tablero despues de autenticacion interactiva en el navegador.
// Las credenciales se leen de ZF_ADMIN_EMAIL / ZF_ADMIN_PASSWORD y nunca se
// escriben en la evidencia.

import { createRequire } from 'node:module';
import { writeFileSync } from 'node:fs';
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

const navegador = await chromium.launch({
  headless: true,
  executablePath: 'C:/Users/CRIST/AppData/Local/ms-playwright/chromium-1248/chrome-win64/chrome.exe',
  args: ['--no-sandbox'],
});
const contexto = await navegador.newContext({ viewport: { width: 1440, height: 1000 }, deviceScaleFactor: 1 });
const pagina = await contexto.newPage();
const errores = [];
pagina.on('console', (m) => {
  if (m.type() === 'error') errores.push(m.text().slice(0, 300));
});
pagina.on('pageerror', (e) => errores.push(String(e).slice(0, 300)));

const registro = {
  inicio_utc: new Date().toISOString(),
  url_inicial: 'http://localhost:5173/login',
  pasos: [],
};

await pagina.goto('http://localhost:5173/login', { waitUntil: 'networkidle', timeout: 60000 });
registro.pasos.push({ paso: 'carga_login', url: pagina.url(), titulo: await pagina.title() });

await pagina.locator('input[name="email"]').fill(email);
await pagina.locator('input[name="password"]').fill(password);
await pagina.getByRole('button', { name: /Ingresar al Sistema/i }).click();
await pagina.waitForURL(/\/dashboard/, { timeout: 60000 });
await pagina.waitForLoadState('networkidle', { timeout: 60000 });
registro.pasos.push({ paso: 'login_redireccion', url: pagina.url() });

await pagina.screenshot({ path: join(here, 'tablero_dashboard.png'), fullPage: true });
registro.pasos.push({ paso: 'captura_tablero', archivo: 'tablero_dashboard.png' });

const encabezados = await pagina.locator('h1, h2, h3').allTextContents();
registro.encabezados = encabezados.map((s) => s.trim()).filter(Boolean).slice(0, 30);
registro.token_presente = await pagina.evaluate(() => Boolean(localStorage.getItem('zfe_token')));
registro.errores_consola = errores;
registro.fin_utc = new Date().toISOString();

writeFileSync(join(here, 'tablero_captura.json'), JSON.stringify(registro, null, 2), 'utf8');
console.log(JSON.stringify({ pasos: registro.pasos, token_presente: registro.token_presente, errores: errores.length }, null, 2));

await navegador.close();
