/**
 * Build-time guard for production bundles.
 *
 * Ensures that a production build never ships with mocks enabled, a missing or
 * placeholder API URL, or a non-absolute (relative/localhost) API URL.
 *
 * Pure function so it can be unit-tested without running Vite.
 */
export interface BuildEnv {
  VITE_USE_MOCKS?: string;
  VITE_API_URL?: string;
  VITE_API_ALLOW_RELATIVE?: string;
}

export function assertProductionEnv(mode: string, env: BuildEnv): void {
  if (mode !== 'production') {
    return;
  }

  const mocks = env.VITE_USE_MOCKS;
  if (mocks !== 'false') {
    throw new Error(
      `[build-guard] VITE_USE_MOCKS must be 'false' in production (got: ${mocks ?? 'undefined'})`
    );
  }

  const apiUrl = env.VITE_API_URL;
  if (!apiUrl) {
    throw new Error('[build-guard] VITE_API_URL is required in production');
  }
  if (apiUrl.includes('PLACEHOLDER') || apiUrl.includes('localhost') || apiUrl.includes('127.0.0.1')) {
    throw new Error(`[build-guard] VITE_API_URL must not be a placeholder or localhost in production (got: ${apiUrl})`);
  }
  const allowRelative = env.VITE_API_ALLOW_RELATIVE === 'true';
  if (!allowRelative && !/^https?:\/\//.test(apiUrl)) {
    throw new Error(`[build-guard] VITE_API_URL must be an absolute URL in production (got: ${apiUrl})`);
  }
}