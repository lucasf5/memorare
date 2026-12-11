import { useState, type FormEvent } from 'react';
import { useSession } from '../api/session';

/** Sign in or create an account. Registration signs in right away. */
export function Login() {
  const { signIn } = useSession();
  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setError(null);
    try {
      await signIn(mode, String(form.get('email')), String(form.get('password')));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Não foi possível entrar.');
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="auth">
      <section className="auth-intro">
        <p className="eyebrow">Repetição espaçada com FSRS</p>
        <h1>Lembre do que estudou, no dia certo.</h1>
        <p>
          O Memorare calcula para cada cartão quando você está a ponto de esquecê-lo e o traz de volta nessa hora. Menos
          revisões, mais memória.
        </p>
      </section>
      <form className="card auth-form" onSubmit={submit}>
        <div className="tabs" role="tablist" aria-label="Acesso">
          <button type="button" role="tab" aria-selected={mode === 'login'} onClick={() => setMode('login')}>
            Entrar
          </button>
          <button type="button" role="tab" aria-selected={mode === 'register'} onClick={() => setMode('register')}>
            Criar conta
          </button>
        </div>
        <label className="field">
          E-mail
          <input name="email" type="email" autoComplete="email" required />
        </label>
        <label className="field">
          Senha
          <input
            name="password"
            type="password"
            minLength={8}
            autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
            required
          />
          {mode === 'register' && <span className="hint">Pelo menos 8 caracteres.</span>}
        </label>
        {error && (
          <p className="form-error" role="alert">
            {error}
          </p>
        )}
        <button type="submit" className="btn btn-primary" disabled={busy}>
          {busy ? 'Aguarde…' : mode === 'login' ? 'Entrar' : 'Criar conta'}
        </button>
      </form>
    </main>
  );
}
