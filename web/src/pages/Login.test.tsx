import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { tokenStore } from '../api/client';
import { SessionProvider } from '../api/session';
import { Login } from './Login';

function renderLogin() {
  render(
    <QueryClientProvider client={new QueryClient()}>
      <SessionProvider>
        <Login />
      </SessionProvider>
    </QueryClientProvider>,
  );
}

describe('Login', () => {
  it('creates an account and keeps the token', async () => {
    const fetchMock = vi
      .spyOn(globalThis, 'fetch')
      .mockResolvedValue(new Response(JSON.stringify({ access_token: 'tok', token_type: 'bearer' }), { status: 201 }));
    const user = userEvent.setup();
    renderLogin();

    await user.click(screen.getByRole('tab', { name: 'Criar conta' }));
    await user.type(screen.getByLabelText('E-mail'), 'ana@exemplo.com');
    await user.type(screen.getByLabelText(/Senha/), 'segredo-forte');
    await user.click(screen.getByRole('button', { name: 'Criar conta' }));

    expect(fetchMock.mock.calls[0]?.[0]).toBe('/api/auth/register');
    await vi.waitFor(() => expect(tokenStore.get()).toBe('tok'));
  });

  it('shows the API error', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      new Response(JSON.stringify({ detail: 'E-mail ou senha incorretos.' }), { status: 401 }),
    );
    const user = userEvent.setup();
    renderLogin();

    await user.type(screen.getByLabelText('E-mail'), 'ana@exemplo.com');
    await user.type(screen.getByLabelText(/Senha/), 'senha-errada');
    await user.click(screen.getByRole('button', { name: 'Entrar' }));

    expect((await screen.findByRole('alert')).textContent).toBe('E-mail ou senha incorretos.');
    expect(tokenStore.get()).toBeNull();
  });
});
