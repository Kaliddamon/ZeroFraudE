import { describe, it, expect } from 'vitest';
import { assertProductionEnv } from './buildGuard';

describe('assertProductionEnv', () => {
  it('does nothing in non-production modes', () => {
    expect(() => assertProductionEnv('development', {})).not.toThrow();
    expect(() => assertProductionEnv('staging', { VITE_USE_MOCKS: 'true' })).not.toThrow();
  });

  it('throws when VITE_USE_MOCKS is not false in production', () => {
    expect(() => assertProductionEnv('production', {})).toThrow(/VITE_USE_MOCKS/);
    expect(() => assertProductionEnv('production', { VITE_USE_MOCKS: 'true' })).toThrow(/VITE_USE_MOCKS/);
  });

  it('throws when VITE_API_URL is missing in production', () => {
    expect(() =>
      assertProductionEnv('production', { VITE_USE_MOCKS: 'false' })
    ).toThrow(/VITE_API_URL is required/);
  });

  it('throws on placeholder / localhost / relative URLs', () => {
    const base = { VITE_USE_MOCKS: 'false' };
    expect(() => assertProductionEnv('production', { ...base, VITE_API_URL: 'https://BACKEND_URL_PLACEHOLDER/api/v1' })).toThrow(/placeholder/);
    expect(() => assertProductionEnv('production', { ...base, VITE_API_URL: 'http://localhost:8081/api/v1' })).toThrow(/localhost/);
    expect(() => assertProductionEnv('production', { ...base, VITE_API_URL: '/api/v1' })).toThrow(/absolute URL/);
  });

  it('allows relative URLs when VITE_API_ALLOW_RELATIVE=true', () => {
    expect(() =>
      assertProductionEnv('production', {
        VITE_USE_MOCKS: 'false',
        VITE_API_URL: '/api/v1',
        VITE_API_ALLOW_RELATIVE: 'true',
      })
    ).not.toThrow();
  });

  it('passes with valid production env', () => {
    expect(() =>
      assertProductionEnv('production', {
        VITE_USE_MOCKS: 'false',
        VITE_API_URL: 'https://zerofraude-backend.onrender.com/api/v1',
      })
    ).not.toThrow();
  });
});