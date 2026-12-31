import { describe, it, expect, beforeEach, vi } from 'vitest';
import {
  apiFetch,
  fetchMe,
  loginWithGoogle,
  LOGIN_RETRY_DELAY,
  logout,
  deleteAccount,
} from './auth.js';

// A minimal Response-like stub so we don't depend on a real network layer.
function mockResponse({ ok = true, status = 200, json = {} } = {}) {
  return { ok, status, json: async () => json };
}

describe('apiFetch', () => {
  beforeEach(() => {
    vi.stubGlobal('fetch', vi.fn());
  });

  it('sends credentials and prefixes the API base URL', async () => {
    fetch.mockResolvedValue(mockResponse());
    await apiFetch('/auth/me/');
    expect(fetch).toHaveBeenCalledTimes(1);
    const [url, options] = fetch.mock.calls[0];
    expect(url).toMatch(/\/auth\/me\/$/);
    expect(options.credentials).toBe('include');
  });

  it('drops a trailing slash from the configured API URL', async () => {
    // A base URL ending in "/" sent every request to "//deck/" (2026-12-22).
    vi.stubEnv('VITE_API_URL', 'https://api.example/');
    vi.resetModules();
    const { apiFetch: freshApiFetch } = await import('./auth.js');
    fetch.mockResolvedValue(mockResponse());
    await freshApiFetch('/deck/');
    expect(fetch.mock.calls[0][0]).toBe('https://api.example/deck/');
    vi.unstubAllEnvs();
  });

  it('merges caller options over the defaults', async () => {
    fetch.mockResolvedValue(mockResponse());
    await apiFetch('/auth/logout/', { method: 'POST' });
    const [, options] = fetch.mock.calls[0];
    expect(options.method).toBe('POST');
    expect(options.credentials).toBe('include');
  });

  it('returns the response even on a non-ok status (no throw)', async () => {
    fetch.mockResolvedValue(mockResponse({ ok: false, status: 500 }));
    const res = await apiFetch('/boom/');
    expect(res.status).toBe(500);
  });

  it('rethrows network-level failures', async () => {
    fetch.mockRejectedValue(new Error('offline'));
    await expect(apiFetch('/auth/me/')).rejects.toThrow('offline');
  });
});

describe('fetchMe', () => {
  beforeEach(() => vi.stubGlobal('fetch', vi.fn()));

  it('returns parsed JSON on success', async () => {
    fetch.mockResolvedValue(mockResponse({ json: { authenticated: true } }));
    await expect(fetchMe()).resolves.toEqual({ authenticated: true });
  });

  it('throws on a non-ok status', async () => {
    fetch.mockResolvedValue(mockResponse({ ok: false, status: 401 }));
    await expect(fetchMe()).rejects.toThrow('401');
  });
});

describe('loginWithGoogle', () => {
  beforeEach(() => {
    vi.stubGlobal('fetch', vi.fn());
    LOGIN_RETRY_DELAY.ms = 0;
  });

  it('POSTs the credential as JSON and returns the parsed body', async () => {
    fetch.mockResolvedValue(mockResponse({ json: { authenticated: true } }));
    const data = await loginWithGoogle('token-abc');
    const [, options] = fetch.mock.calls[0];
    expect(options.method).toBe('POST');
    expect(options.headers['Content-Type']).toBe('application/json');
    expect(JSON.parse(options.body)).toEqual({ credential: 'token-abc' });
    expect(data).toEqual({ authenticated: true });
  });

  it('throws the server-provided error message when present', async () => {
    fetch.mockResolvedValue(
      mockResponse({ ok: false, status: 401, json: { error: 'bad token' } }),
    );
    await expect(loginWithGoogle('x')).rejects.toThrow('bad token');
  });

  it('falls back to a status-based message when no error field', async () => {
    fetch.mockResolvedValue(mockResponse({ ok: false, status: 500, json: {} }));
    await expect(loginWithGoogle('x')).rejects.toThrow('500');
  });

  it('retries once after a 5xx and succeeds', async () => {
    fetch
      .mockResolvedValueOnce(mockResponse({ ok: false, status: 500, json: {} }))
      .mockResolvedValueOnce(mockResponse({ json: { authenticated: true } }));
    await expect(loginWithGoogle('x')).resolves.toEqual({ authenticated: true });
    expect(fetch).toHaveBeenCalledTimes(2);
    expect(JSON.parse(fetch.mock.calls[1][1].body)).toEqual({ credential: 'x' });
  });

  it('retries once after a network failure and succeeds', async () => {
    fetch
      .mockRejectedValueOnce(new Error('offline'))
      .mockResolvedValueOnce(mockResponse({ json: { authenticated: true } }));
    await expect(loginWithGoogle('x')).resolves.toEqual({ authenticated: true });
    expect(fetch).toHaveBeenCalledTimes(2);
  });

  it('gives up after one retry', async () => {
    fetch.mockResolvedValue(mockResponse({ ok: false, status: 502, json: {} }));
    await expect(loginWithGoogle('x')).rejects.toThrow('502');
    expect(fetch).toHaveBeenCalledTimes(2);
  });

  it('never retries a 4xx', async () => {
    fetch.mockResolvedValue(mockResponse({ ok: false, status: 401, json: { error: 'bad token' } }));
    await expect(loginWithGoogle('x')).rejects.toThrow('bad token');
    expect(fetch).toHaveBeenCalledTimes(1);
  });

  it('keeps the status when a 5xx body is not JSON', async () => {
    fetch.mockResolvedValue({
      ok: false, status: 503, json: async () => { throw new SyntaxError('not json'); },
    });
    await expect(loginWithGoogle('x')).rejects.toThrow('503');
  });
});

describe('logout / deleteAccount', () => {
  beforeEach(() => vi.stubGlobal('fetch', vi.fn()));

  it('logout POSTs and returns JSON', async () => {
    fetch.mockResolvedValue(mockResponse({ json: { ok: true } }));
    await expect(logout()).resolves.toEqual({ ok: true });
    expect(fetch.mock.calls[0][1].method).toBe('POST');
  });

  it('deleteAccount uses the DELETE method', async () => {
    fetch.mockResolvedValue(mockResponse({ json: { ok: true } }));
    await deleteAccount();
    expect(fetch.mock.calls[0][1].method).toBe('DELETE');
  });

  it('deleteAccount throws on a non-ok status', async () => {
    fetch.mockResolvedValue(mockResponse({ ok: false, status: 401 }));
    await expect(deleteAccount()).rejects.toThrow('401');
  });
});
