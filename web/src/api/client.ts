import type { Card, Deck, Grade, ImportResult, Queue, Stats } from './types';

const TOKEN_KEY = 'memorare.token';

/** Error with the API's message, ready to show to the learner. */
export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
    this.name = 'ApiError';
  }
}

export const tokenStore = {
  get(): string | null {
    try {
      return localStorage.getItem(TOKEN_KEY);
    } catch {
      return null;
    }
  },
  set(token: string | null): void {
    try {
      if (token) localStorage.setItem(TOKEN_KEY, token);
      else localStorage.removeItem(TOKEN_KEY);
    } catch {
      // Private mode or storage disabled: the session just won't persist.
    }
  },
};

/** FastAPI errors come as `{detail: string}` or, for validation, `{detail: [{msg}]}`. */
async function errorMessage(response: Response): Promise<string> {
  try {
    const body: unknown = await response.json();
    if (body && typeof body === 'object' && 'detail' in body) {
      const detail = (body as { detail: unknown }).detail;
      if (typeof detail === 'string') return detail;
      if (Array.isArray(detail) && detail.length > 0) {
        const first = detail[0] as { msg?: unknown };
        if (typeof first.msg === 'string') return 'Confira os campos: ' + first.msg;
      }
    }
  } catch {
    // Not JSON: fall through to a generic message.
  }
  return response.status >= 500 ? 'O servidor não respondeu. Tente de novo.' : 'Não foi possível concluir.';
}

/** Typed fetch wrapper: adds the bearer token and turns failures into ApiError. */
export async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  const token = tokenStore.get();
  if (token) headers.set('Authorization', `Bearer ${token}`);
  if (init.body && !(init.body instanceof FormData)) headers.set('Content-Type', 'application/json');
  const response = await fetch(`/api${path}`, { ...init, headers });
  if (!response.ok) throw new ApiError(response.status, await errorMessage(response));
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

const json = (body: unknown): string => JSON.stringify(body);

export const api = {
  register: (email: string, password: string) =>
    request<{ access_token: string }>('/auth/register', { method: 'POST', body: json({ email, password }) }),
  login: (email: string, password: string) =>
    request<{ access_token: string }>('/auth/login', { method: 'POST', body: json({ email, password }) }),
  me: () => request<{ id: number; email: string }>('/auth/me'),
  decks: () => request<Deck[]>('/decks'),
  deck: (id: number) => request<Deck>(`/decks/${id}`),
  createDeck: (name: string, description: string) =>
    request<Deck>('/decks', { method: 'POST', body: json({ name, description }) }),
  deleteDeck: (id: number) => request<void>(`/decks/${id}`, { method: 'DELETE' }),
  cards: (deckId: number, q: string) =>
    request<Card[]>(`/decks/${deckId}/cards${q ? `?q=${encodeURIComponent(q)}` : ''}`),
  createCard: (deckId: number, card: Pick<Card, 'front' | 'back' | 'tags'>) =>
    request<Card>(`/decks/${deckId}/cards`, { method: 'POST', body: json(card) }),
  updateCard: (id: number, card: Pick<Card, 'front' | 'back' | 'tags'>) =>
    request<Card>(`/cards/${id}`, { method: 'PATCH', body: json(card) }),
  deleteCard: (id: number) => request<void>(`/cards/${id}`, { method: 'DELETE' }),
  importCsv: (deckId: number, file: File) => {
    const form = new FormData();
    form.append('file', file);
    return request<ImportResult>(`/decks/${deckId}/import`, { method: 'POST', body: form });
  },
  queue: (deckId?: number) => request<Queue>(`/study/queue?limit=50${deckId ? `&deck_id=${deckId}` : ''}`),
  review: (cardId: number, grade: Grade) =>
    request<{ card: Card; review_id: number }>('/study/review', { method: 'POST', body: json({ card_id: cardId, grade }) }),
  undo: () => request<Card>('/study/undo', { method: 'POST' }),
  stats: (tz: string) => request<Stats>(`/stats?tz=${encodeURIComponent(tz)}`),
};
