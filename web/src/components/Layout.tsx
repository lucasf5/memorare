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
            <rect className="brand-card" x="6" y="12" width="52" height="40" rx="3" />
            <line className="brand-rule" x1="6" y1="22" x2="58" y2="22" />
            <line className="brand-line" x1="14" y1="32" x2="50" y2="32" />
            <line className="brand-line" x1="14" y1="41" x2="42" y2="41" />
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
