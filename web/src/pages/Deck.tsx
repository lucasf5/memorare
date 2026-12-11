import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useDeferredValue, useState, type FormEvent } from 'react';
import { Link, useNavigate, useParams } from 'react-router';
import { api } from '../api/client';
import type { Card, ImportResult } from '../api/types';
import { Dialog } from '../components/Dialog';
import { Empty, ErrorState, Loading } from '../components/States';
import { stateLabel } from '../lib/format';

type Editing = { mode: 'new' } | { mode: 'edit'; card: Card } | null;

const dateFormat = new Intl.DateTimeFormat('pt-BR', { day: '2-digit', month: 'short' });

/** One deck: searchable card table, add/edit dialog and CSV import. */
export function DeckPage() {
  const deckId = Number(useParams().deckId);
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [search, setSearch] = useState('');
  const query = useDeferredValue(search.trim());
  const [editing, setEditing] = useState<Editing>(null);
  const [importing, setImporting] = useState(false);
  const [importResult, setImportResult] = useState<ImportResult | null>(null);

  const deck = useQuery({ queryKey: ['deck', deckId], queryFn: () => api.deck(deckId) });
  const cards = useQuery({ queryKey: ['cards', deckId, query], queryFn: () => api.cards(deckId, query) });

  const refresh = () => {
    void queryClient.invalidateQueries({ queryKey: ['cards', deckId] });
    void queryClient.invalidateQueries({ queryKey: ['deck', deckId] });
    void queryClient.invalidateQueries({ queryKey: ['decks'] });
  };

  const save = useMutation({
    mutationFn: (input: { front: string; back: string; tags: string[] }) =>
      editing?.mode === 'edit' ? api.updateCard(editing.card.id, input) : api.createCard(deckId, input),
    onSuccess: () => {
      setEditing(null);
      refresh();
    },
  });
  const remove = useMutation({ mutationFn: api.deleteCard, onSuccess: refresh });
  const removeDeck = useMutation({
    mutationFn: () => api.deleteDeck(deckId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['decks'] });
      void navigate('/');
    },
  });
  const upload = useMutation({
    mutationFn: (file: File) => api.importCsv(deckId, file),
    onSuccess: (result) => {
      setImportResult(result);
      refresh();
    },
  });

  function submitCard(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    save.mutate({
      front: String(form.get('front')),
      back: String(form.get('back')),
      tags: String(form.get('tags') ?? '')
        .split(/[\s,]+/)
        .filter(Boolean),
    });
  }

  function submitImport(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const file = new FormData(event.currentTarget).get('file');
    if (file instanceof File && file.size > 0) upload.mutate(file);
  }

  if (deck.isPending) return <Loading label="Carregando baralho" />;
  if (deck.isError) return <ErrorState error={deck.error} onRetry={() => void deck.refetch()} />;

  return (
    <>
      <nav className="crumbs" aria-label="Você está em">
        <Link to="/">Baralhos</Link> / <span>{deck.data.name}</span>
      </nav>
      <header className="page-head">
        <div>
          <h1>{deck.data.name}</h1>
          <p className="muted">
            {deck.data.total} cartões · {deck.data.due} para hoje · {deck.data.new} novos
          </p>
        </div>
        <div className="actions">
          {deck.data.due > 0 && (
            <Link className="btn btn-primary" to={`/estudar?baralho=${deckId}`}>
              Estudar
            </Link>
          )}
          <button type="button" className="btn" onClick={() => setEditing({ mode: 'new' })}>
            Novo cartão
          </button>
          <button
            type="button"
            className="btn"
            onClick={() => {
              setImportResult(null);
              upload.reset();
              setImporting(true);
            }}
          >
            Importar CSV
          </button>
        </div>
      </header>

      <div className="toolbar">
        <label className="search">
          <span className="sr-only">Buscar cartões</span>
          <input
            type="search"
            placeholder="Buscar na frente ou no verso"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
          />
        </label>
      </div>

      {cards.isPending ? (
        <Loading label="Carregando cartões" />
      ) : cards.isError ? (
        <ErrorState error={cards.error} onRetry={() => void cards.refetch()} />
      ) : cards.data.length === 0 ? (
        <Empty title={query ? 'Nenhum cartão encontrado' : 'Este baralho ainda está vazio'}>
          {!query && <p className="muted">Crie o primeiro cartão ou importe uma planilha.</p>}
        </Empty>
      ) : (
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th scope="col">Frente</th>
                <th scope="col">Verso</th>
                <th scope="col">Estado</th>
                <th scope="col">Próxima</th>
                <th scope="col">
                  <span className="sr-only">Ações</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {cards.data.map((card) => (
                <tr key={card.id}>
                  <td data-label="Frente">
                    <strong>{card.front}</strong>
                    {card.tags.length > 0 && (
                      <span className="tags">
                        {card.tags.map((tag) => (
                          <span key={tag} className="tag">
                            {tag}
                          </span>
                        ))}
                      </span>
                    )}
                  </td>
                  <td data-label="Verso">{card.back}</td>
                  <td data-label="Estado">
                    <span className={`pill pill-${card.state}`}>{stateLabel[card.state]}</span>
                  </td>
                  <td data-label="Próxima" className="num">
                    {dateFormat.format(new Date(card.due))}
                  </td>
                  <td className="row-actions">
                    <button type="button" className="btn btn-ghost btn-small" onClick={() => setEditing({ mode: 'edit', card })}>
                      Editar
                    </button>
                    <button
                      type="button"
                      className="btn btn-ghost btn-small btn-danger"
                      onClick={() => remove.mutate(card.id)}
                      aria-label={`Excluir o cartão ${card.front}`}
                    >
                      Excluir
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <details className="danger-zone">
        <summary>Excluir baralho</summary>
        <p className="muted">Apaga o baralho, todos os cartões e o histórico de revisões dele. Não dá para desfazer.</p>
        <button type="button" className="btn btn-danger" onClick={() => removeDeck.mutate()} disabled={removeDeck.isPending}>
          Excluir “{deck.data.name}”
        </button>
      </details>

      <Dialog open={editing !== null} title={editing?.mode === 'edit' ? 'Editar cartão' : 'Novo cartão'} onClose={() => setEditing(null)}>
        <form className="stack" onSubmit={submitCard}>
          <label className="field">
            Frente
            <textarea name="front" required rows={3} defaultValue={editing?.mode === 'edit' ? editing.card.front : ''} />
          </label>
          <label className="field">
            Verso
            <textarea name="back" required rows={3} defaultValue={editing?.mode === 'edit' ? editing.card.back : ''} />
          </label>
          <label className="field">
            Tags <span className="hint">separadas por espaço</span>
            <input name="tags" defaultValue={editing?.mode === 'edit' ? editing.card.tags.join(' ') : ''} />
          </label>
          {save.isError && (
            <p className="form-error" role="alert">
              {save.error.message}
            </p>
          )}
          <div className="actions">
            <button type="button" className="btn btn-ghost" onClick={() => setEditing(null)}>
              Cancelar
            </button>
            <button type="submit" className="btn btn-primary" disabled={save.isPending}>
              Salvar
            </button>
          </div>
        </form>
      </Dialog>

      <Dialog open={importing} title="Importar cartões de um CSV" onClose={() => setImporting(false)}>
        <form className="stack" onSubmit={submitImport}>
          <p className="muted">
            Uma linha por cartão: <code>frente,verso,tags</code>. Vírgula ou ponto e vírgula; a primeira linha pode ser o
            cabeçalho.
          </p>
          <label className="field">
            Arquivo
            <input name="file" type="file" accept=".csv,text/csv" required />
          </label>
          {upload.isError && (
            <p className="form-error" role="alert">
              {upload.error.message}
            </p>
          )}
          {importResult && (
            <div className="import-result" role="status">
              <p>
                <strong>{importResult.imported}</strong> {importResult.imported === 1 ? 'cartão importado' : 'cartões importados'}.
              </p>
              {importResult.errors.length > 0 && (
                <>
                  <p>Linhas ignoradas:</p>
                  <ul>
                    {importResult.errors.map((error) => (
                      <li key={`${error.row}-${error.message}`}>
                        {error.row > 0 ? `Linha ${error.row}: ` : ''}
                        {error.message}
                      </li>
                    ))}
                  </ul>
                </>
              )}
            </div>
          )}
          <div className="actions">
            <button type="button" className="btn btn-ghost" onClick={() => setImporting(false)}>
              {importResult ? 'Concluir' : 'Cancelar'}
            </button>
            <button type="submit" className="btn btn-primary" disabled={upload.isPending}>
              {upload.isPending ? 'Importando…' : 'Importar'}
            </button>
          </div>
        </form>
      </Dialog>
    </>
  );
}
