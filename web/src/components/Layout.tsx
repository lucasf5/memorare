import { NavLink, Outlet } from 'react-router';
import { useSession } from '../api/session';

/** App frame: brand, main navigation and the page outlet. */
export function Layout() {
  const { signOut } = useSession();
  return (
    <div className="shell">
      <a className="skip" href="#conteudo">
        Pular para o conteúdo
      </a>
      <header className="topbar">
        <NavLink to="/" className="brand" aria-label="Memorare, início">
          <svg viewBox="0 0 64 64" aria-hidden="true">
            <rect width="64" height="64" rx="14" />
            <path d="M14 44V22l10 12 8-10 8 10 10-12v22" />
          </svg>
          Memorare
        </NavLink>
        <nav className="nav" aria-label="Principal">
          <NavLink to="/" end>
            Baralhos
          </NavLink>
          <NavLink to="/estudar">Estudar</NavLink>
          <NavLink to="/estatisticas">Estatísticas</NavLink>
        </nav>
        <button type="button" className="btn btn-ghost" onClick={signOut}>
          Sair
        </button>
      </header>
      <main id="conteudo" className="page">
        <Outlet />
      </main>
    </div>
  );
}
