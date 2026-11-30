import { readFileSync, existsSync } from 'node:fs';
import { resolve } from 'node:path';

function loadEnvFile(file) {
  const out = {};
  if (!existsSync(file)) return out;
  for (const line of readFileSync(file, 'utf8').split(/\r?\n/)) {
    const trimmed = line.trim();
    if (!trimmed || trimmed.startsWith('#')) continue;
    const idx = trimmed.indexOf('=');
    if (idx === -1) continue;
    const key = trimmed.slice(0, idx).trim();
    let val = trimmed.slice(idx + 1).trim();
    if ((val.startsWith('"') && val.endsWith('"')) || (val.startsWith("'") && val.endsWith("'"))) {
      val = val.slice(1, -1);
    }
    out[key] = val;
  }
  return out;
}

const cwd = process.cwd();
const env = {
  ...loadEnvFile(resolve(cwd, '.env')),
  ...loadEnvFile(resolve(cwd, '.env.local')),
  ...loadEnvFile(resolve(cwd, '.env.production')),
  ...loadEnvFile(resolve(cwd, '.env.production.local')),
  ...process.env,
};

const mocks = env.VITE_USE_MOCKS;
if (mocks !== 'false') {
  console.error(`[check-build-env] VITE_USE_MOCKS must be 'false' in production (got: ${mocks ?? 'undefined'})`);
  process.exit(1);
}

const apiUrl = env.VITE_API_URL;
if (!apiUrl) {
  console.error('[check-build-env] VITE_API_URL is required in production');
  process.exit(1);
}
if (apiUrl.includes('PLACEHOLDER') || apiUrl.includes('localhost') || apiUrl.includes('127.0.0.1')) {
  console.error(`[check-build-env] VITE_API_URL must not be a placeholder or localhost in production (got: ${apiUrl})`);
  process.exit(1);
}
// A reverse proxy (nginx in the production image) serves the API under the
// same origin, so a relative URL is valid when explicitly allowed. Keep this
// check aligned with src/lib/buildGuard.ts.
const allowRelative = env.VITE_API_ALLOW_RELATIVE === 'true';
if (!allowRelative && !/^https?:\/\//.test(apiUrl)) {
  console.error(`[check-build-env] VITE_API_URL must be an absolute URL in production (got: ${apiUrl})`);
  process.exit(1);
}

console.log('[check-build-env] OK');