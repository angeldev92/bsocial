import { afterEach, describe, expect, it, vi } from 'vitest';
import { api, setAccessToken } from '@/lib/api';

describe('api client', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    setAccessToken(null);
  });

  it('sends the CSRF header when refreshing the session cookie', async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ access_token: 'new-token', expires_in: 900 }), {
        status: 200,
        headers: { 'content-type': 'application/json' },
      }),
    );
    vi.stubGlobal('fetch', fetchMock);

    await api.auth.refresh();

    const [, init] = fetchMock.mock.calls[0];
    expect(init.method).toBe('POST');
    expect(init.credentials).toBe('include');
    expect(init.headers['x-csrf']).toBe('1');
  });

  it('surfaces the server error code on a failed request', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ error: { code: 'unauthorized', message: 'Session has been revoked' } }), {
          status: 401,
          headers: { 'content-type': 'application/json' },
        }),
      ),
    );
    await expect(api.me.get()).rejects.toMatchObject({ status: 401, code: 'unauthorized' });
  });
});
