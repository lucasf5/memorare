import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState, type FormEvent } from 'react';
import { Link } from 'react-router';
import { api } from '../api/client';
import { Dialog } from '../components/Dialog';
import { Empty, ErrorState, Loading } from '../components/States';

/** Home: every deck with what is due, plus a shortcut to study everything. */
export function Decks() {
  const queryClient = useQueryClient();
  const decks = useQuery({ queryKey: ['decks'], queryFn: api.decks });
  const [creating, setCreating] = useState(false);
  const create = useMutation({
    mutationFn: ({ name, description }: { name: string; description: string }) => api.createDeck(name, description),
    onSuccess: () => {
      setCreating(false);
      void queryClient.invalidateQueries({ queryKey: ['decks'] });
    },
  });

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    create.mutate({ name: String(form.get('name')), description: String(form.get('description') ?? '') });
  }

  if (decks.isPending) return <Loading label="Carregando baralhos" />;
  if (decks.isError) return <ErrorState error={decks.error} onRetry={() => void decks.refetch()} />;

  const due = decks.data.reduce((sum, d) => sum + d.due, 0);
  return (
    <>
      <header className="page-head">
        <div>
          <h1>Baralhos</h1>
          <p className="muted">
            {due > 0 ? `${due} ${due === 1 ? 'cartão para revisar' : 'cartões para revisar'} hoje.` : 'Nada para revisar agora.'}
          </p>
        </div>
        <div className="actions">
          {due > 0 && (
            <Link className="btn btn-primary" to="/estudar">
              Estudar tudo
            </Link>
          )}
          <button type="button" className="btn" onClick={() => setCreating(true)}>
            Novo baralho
          </button>
        </div>
      </header>

      {decks.data.length === 0 ? (
        <Empty title="Comece criando um baralho">
          <p className="muted">Depois adicione cartões um a um ou importe uma planilha CSV.</p>
          <button type="button" className="btn btn-primary" onClick={() => setCreating(true)}>
            Criar baralho
          </button>
        </Empty>
      ) : (
        <ul className="deck-grid">
          {decks.data.map((deck) => (
            <li key={deck.id} className="card deck">
              <Link to={`/baralhos/${deck.id}`} className="deck-link">
                <h2>{deck.name}</h2>
                {deck.description && <p className="muted">{deck.description}</p>}
              </Link>
              <dl className="deck-numbers">
                <div>
                  <dt>Para hoje</dt>
                  <dd className={deck.due > 0 ? 'is-due' : ''}>{deck.due}</dd>
                </div>
                <div>
                  <dt>Novos</dt>
                  <dd>{deck.new}</dd>
                </div>
                <div>
                  <dt>Total</dt>
                  <dd>{deck.total}</dd>
                </div>
              </dl>
              {deck.due > 0 && (
                <Link className="btn btn-primary btn-small" to={`/estudar?baralho=${deck.id}`}>
                  Estudar
                </Link>
              )}
            </li>
          ))}
        </ul>
      )}

      <Dialog open={creating} title="Novo baralho" onClose={() => setCreating(false)}>
        <form className="stack" onSubmit={submit}>
          <label className="field">
            Nome
            <input name="name" required maxLength={120} autoFocus />
          </label>
          <label className="field">
            Descrição <span className="hint">opcional</span>
            <textarea name="description" maxLength={1000} rows={3} />
          </label>
          {create.isError && (
            <p className="form-error" role="alert">
              {create.error.message}
            </p>
          )}
          <div className="actions">
            <button type="button" className="btn btn-ghost" onClick={() => setCreating(false)}>
              Cancelar
            </button>
            <button type="submit" className="btn btn-primary" disabled={create.isPending}>
              Criar
            </button>
          </div>
        </form>
      </Dialog>
    </>
  );
}
