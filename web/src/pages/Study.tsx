import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useCallback, useEffect, useMemo, useState, type CSSProperties } from 'react';
import { Link, useSearchParams } from 'react-router';
import { api } from '../api/client';
import type { Grade, QueueItem } from '../api/types';
import { Empty, ErrorState, Loading } from '../components/States';
import { formatInterval } from '../lib/format';

const GRADES: { grade: Grade; label: string; key: string; field: keyof QueueItem['intervals'] }[] = [
  { grade: 1, label: 'Errei', key: '1', field: 'again' },
  { grade: 2, label: 'Difícil', key: '2', field: 'hard' },
  { grade: 3, label: 'Bom', key: '3', field: 'good' },
  { grade: 4, label: 'Fácil', key: '4', field: 'easy' },
];

/**
 * Study session. The queue is fetched once and walked locally, so grading
 * feels instant; each grade is saved before moving on, and the last one can
 * be undone (U or Ctrl+Z).
 */
export function Study() {
  const [params] = useSearchParams();
  const deckId = params.get('baralho') ? Number(params.get('baralho')) : undefined;
  const queryClient = useQueryClient();
  const queue = useQuery({ queryKey: ['queue', deckId], queryFn: () => api.queue(deckId), refetchOnWindowFocus: false });

  const [index, setIndex] = useState(0);
  const [flipped, setFlipped] = useState(false);
  const [done, setDone] = useState(0);
  const items = useMemo(() => queue.data?.items ?? [], [queue.data]);
  const current = items[index];

  const invalidate = useCallback(() => {
    void queryClient.invalidateQueries({ queryKey: ['decks'] });
    void queryClient.invalidateQueries({ queryKey: ['stats'] });
  }, [queryClient]);

  const review = useMutation({
    mutationFn: ({ cardId, grade }: { cardId: number; grade: Grade }) => api.review(cardId, grade),
    onSuccess: () => {
      setIndex((i) => i + 1);
      setDone((d) => d + 1);
      setFlipped(false);
      invalidate();
    },
  });
  const undo = useMutation({
    mutationFn: api.undo,
    onSuccess: () => {
      setIndex((i) => Math.max(i - 1, 0));
      setDone((d) => Math.max(d - 1, 0));
      setFlipped(true);
      invalidate();
    },
  });

  const grade = useCallback(
    (g: Grade) => {
      if (current && flipped && !review.isPending) review.mutate({ cardId: current.card.id, grade: g });
    },
    [current, flipped, review],
  );

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (event.target instanceof HTMLElement && event.target.closest('input, textarea, select')) return;
      if ((event.key === 'z' && (event.ctrlKey || event.metaKey)) || event.key.toLowerCase() === 'u') {
        if (done > 0 && !undo.isPending) {
          event.preventDefault();
          undo.mutate();
        }
        return;
      }
      if (event.key === ' ' || event.key === 'Enter') {
        if (!current || event.target instanceof HTMLButtonElement) return;
        event.preventDefault();
        setFlipped(true);
        return;
      }
      const match = GRADES.find((g) => g.key === event.key);
      if (match) grade(match.grade);
    }
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [current, done, grade, undo]);

  if (queue.isPending) return <Loading label="Montando a sessão" />;
  if (queue.isError) return <ErrorState error={queue.error} onRetry={() => void queue.refetch()} />;

  const total = items.length;
  const progress = total === 0 ? 0 : Math.min(done / total, 1);

  if (!current) {
    return (
      <Empty title={total === 0 ? 'Tudo em dia' : 'Sessão concluída'}>
        <p className="muted">
          {total === 0
            ? 'Nenhum cartão vence agora. Volte mais tarde ou adicione cartões novos.'
            : `Você revisou ${done} ${done === 1 ? 'cartão' : 'cartões'}. Os que errou voltam em alguns minutos.`}
        </p>
        <div className="actions">
          {done > 0 && (
            <button type="button" className="btn" onClick={() => undo.mutate()} disabled={undo.isPending}>
              Desfazer a última
            </button>
          )}
          <button
            type="button"
            className="btn btn-primary"
            onClick={() => {
              setIndex(0);
              setDone(0);
              void queue.refetch();
            }}
          >
            Buscar mais cartões
          </button>
          <Link className="btn btn-ghost" to="/estatisticas">
            Ver estatísticas
          </Link>
        </div>
      </Empty>
    );
  }

  return (
    <section className="study" aria-label="Sessão de estudo">
      <div className="study-head">
        <div
          className="progress"
          role="progressbar"
          aria-label="Progresso da sessão"
          aria-valuemin={0}
          aria-valuemax={total}
          aria-valuenow={done}
        >
          <span style={{ '--progress': progress } as CSSProperties} />
        </div>
        <p className="muted small">
          <span className="num">
            {done}/{total}
          </span>{' '}
          revisados
          {queue.data.remaining > total ? ` · ${queue.data.remaining - total} depois desta sessão` : ''}
        </p>
        <button type="button" className="btn btn-ghost btn-small" onClick={() => undo.mutate()} disabled={done === 0 || undo.isPending}>
          Desfazer <kbd>U</kbd>
        </button>
      </div>

      <article className={`flashcard ${flipped ? 'is-flipped' : ''}`} aria-live="polite">
        <p className="flashcard-side">Frente</p>
        <div className="flashcard-front">{current.card.front}</div>
        {flipped && (
          <>
            <hr />
            <p className="flashcard-side">Verso</p>
            <div className="flashcard-back">{current.card.back}</div>
          </>
        )}
      </article>

      {review.isError && (
        <p className="form-error" role="alert">
          {review.error.message}
        </p>
      )}

      {flipped ? (
        <div className="grades" role="group" aria-label="Como foi lembrar?">
          {GRADES.map((g) => (
            <button
              key={g.grade}
              type="button"
              className={`grade grade-${g.grade}`}
              onClick={() => grade(g.grade)}
              disabled={review.isPending}
            >
              <span className="grade-label">
                {g.label} <kbd>{g.key}</kbd>
              </span>
              <span className="grade-interval num">{formatInterval(current.intervals[g.field])}</span>
            </button>
          ))}
        </div>
      ) : (
        <button type="button" className="btn btn-primary btn-wide" onClick={() => setFlipped(true)}>
          Mostrar resposta <kbd>Espaço</kbd>
        </button>
      )}
    </section>
  );
}
