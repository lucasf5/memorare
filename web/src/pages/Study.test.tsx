import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router';
import type { Card, Queue } from '../api/types';
import { Study } from './Study';

function card(id: number, front: string, back: string): Card {
  return {
    id,
    deck_id: 1,
    front,
    back,
    tags: [],
    state: 0,
    due: '2026-03-01T12:00:00Z',
    reps: 0,
    lapses: 0,
    stability: 0,
    difficulty: 0,
  };
}

const queue: Queue = {
  items: [
    { card: card(1, 'carpe diem', 'aproveite o dia'), intervals: { again: 60, hard: 360, good: 600, easy: 8 * 86400 } },
    { card: card(2, 'memento mori', 'lembra que vais morrer'), intervals: { again: 60, hard: 360, good: 600, easy: 8 * 86400 } },
  ],
  remaining: 2,
};

function mockApi() {
  return vi.spyOn(globalThis, 'fetch').mockImplementation((input, init) => {
    const url = String(input);
    const json = (body: unknown) => Promise.resolve(new Response(JSON.stringify(body), { status: 200 }));
    if (url.startsWith('/api/study/queue')) return json(queue);
    if (url === '/api/study/review') {
      const body = JSON.parse(String(init?.body)) as { card_id: number };
      return json({ card: card(body.card_id, '', ''), review_id: body.card_id });
    }
    if (url === '/api/study/undo') return json(card(1, 'carpe diem', 'aproveite o dia'));
    return Promise.resolve(new Response(null, { status: 404 }));
  });
}

function renderStudy() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={['/estudar']}>
        <Study />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe('Study', () => {
  it('flips with Space, grades with the number keys and undoes with U', async () => {
    const fetchMock = mockApi();
    const user = userEvent.setup();
    renderStudy();

    expect(await screen.findByText('carpe diem')).toBeTruthy();
    expect(screen.queryByText('aproveite o dia')).toBeNull();

    await user.keyboard(' ');
    expect(screen.getByText('aproveite o dia')).toBeTruthy();
    expect(screen.getByRole('button', { name: /Bom 3 10 min/ })).toBeTruthy();
    expect(screen.getByRole('button', { name: /Fácil 4 8 d/ })).toBeTruthy();

    await user.keyboard('3');
    expect(await screen.findByText('memento mori')).toBeTruthy();
    expect(screen.getByRole('progressbar').getAttribute('aria-valuenow')).toBe('1');
    const review = fetchMock.mock.calls.find(([url]) => url === '/api/study/review');
    expect(JSON.parse(String(review?.[1]?.body))).toEqual({ card_id: 1, grade: 3 });

    await user.keyboard('u');
    expect(await screen.findByText('carpe diem')).toBeTruthy();
    expect(screen.getByText('aproveite o dia')).toBeTruthy();
    expect(screen.getByRole('progressbar').getAttribute('aria-valuenow')).toBe('0');
  });

  it('ignores grades before the answer is shown', async () => {
    const fetchMock = mockApi();
    const user = userEvent.setup();
    renderStudy();

    await screen.findByText('carpe diem');
    await user.keyboard('4');

    expect(fetchMock.mock.calls.some(([url]) => url === '/api/study/review')).toBe(false);
  });

  it('shows the finished state after the last card', async () => {
    mockApi();
    const user = userEvent.setup();
    renderStudy();

    await screen.findByText('carpe diem');
    await user.keyboard(' 3');
    await screen.findByText('memento mori');
    await user.keyboard(' 1');

    expect(await screen.findByText('Sessão concluída')).toBeTruthy();
    await waitFor(() => expect(screen.getByText(/Você revisou 2 cartões/)).toBeTruthy());
  });
});
