import { ApiError, api, request, tokenStore } from './client';

function respond(status: number, body?: unknown) {
  return vi.spyOn(globalThis, 'fetch').mockResolvedValue(
    new Response(body === undefined ? null : JSON.stringify(body), {
      status,
      headers: { 'Content-Type': 'application/json' },
    }),
  );
}

describe('request', () => {
  it('sends the bearer token and a JSON body', async () => {
    tokenStore.set('abc');
    const fetchMock = respond(200, { id: 1 });

    await api.createDeck('Latim', '');

    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    const headers = new Headers(init.headers);
    expect(url).toBe('/api/decks');
    expect(headers.get('Authorization')).toBe('Bearer abc');
    expect(headers.get('Content-Type')).toBe('application/json');
    expect(init.body).toBe(JSON.stringify({ name: 'Latim', description: '' }));
  });

  it('omits the header when signed out and lets the browser set the multipart type', async () => {
    const fetchMock = respond(200, { imported: 0, errors: [] });

    await api.importCsv(3, new File(['front,back'], 'cards.csv'));

    const init = fetchMock.mock.calls[0]?.[1] as RequestInit;
    const headers = new Headers(init.headers);
    expect(headers.has('Authorization')).toBe(false);
    expect(headers.has('Content-Type')).toBe(false);
  });

  it('turns a FastAPI detail string into an ApiError', async () => {
    respond(409, { detail: 'E-mail já cadastrado.' });

    const error = await request('/auth/register', { method: 'POST' }).catch((e: unknown) => e);

    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({ status: 409, message: 'E-mail já cadastrado.' });
  });

  it('reads the first validation message', async () => {
    respond(422, { detail: [{ msg: 'String should have at least 8 characters' }] });

    await expect(request('/auth/login')).rejects.toThrow('Confira os campos: String should have at least 8 characters');
  });

  it('falls back to a generic message for server errors without JSON', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(new Response('boom', { status: 502 }));

    await expect(request('/decks')).rejects.toThrow('O servidor não respondeu. Tente de novo.');
  });

  it('resolves 204 responses to undefined', async () => {
    respond(204);

    await expect(api.deleteDeck(1)).resolves.toBeUndefined();
  });
});

describe('tokenStore', () => {
  it('round-trips and clears the token', () => {
    tokenStore.set('t');
    expect(tokenStore.get()).toBe('t');
    tokenStore.set(null);
    expect(tokenStore.get()).toBeNull();
  });
});
