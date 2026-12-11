import { Route, Routes } from 'react-router';
import { useSession } from './api/session';
import { Empty } from './components/States';
import { Layout } from './components/Layout';
import { DeckPage } from './pages/Deck';
import { Decks } from './pages/Decks';
import { Login } from './pages/Login';
import { StatsPage } from './pages/Stats';
import { Study } from './pages/Study';

/** Routes; everything but the login screen needs a session. */
export function App() {
  const { signedIn } = useSession();
  if (!signedIn) return <Login />;
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Decks />} />
        <Route path="baralhos/:deckId" element={<DeckPage />} />
        <Route path="estudar" element={<Study />} />
        <Route path="estatisticas" element={<StatsPage />} />
        <Route path="*" element={<Empty title="Página não encontrada" />} />
      </Route>
    </Routes>
  );
}
