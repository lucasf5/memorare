import { useQuery } from '@tanstack/react-query';
import { api } from '../api/client';
import { BarChart, Gauge } from '../components/Charts';
import { ErrorState, Loading } from '../components/States';
import { timeZone } from '../lib/format';

const STATES: { key: 'new' | 'learning' | 'review' | 'relearning'; label: string }[] = [
  { key: 'new', label: 'Novos' },
  { key: 'learning', label: 'Aprendendo' },
  { key: 'review', label: 'Em revisão' },
  { key: 'relearning', label: 'Reaprendendo' },
];

/** Dashboard: activity, retention against the 90% target and the coming workload. */
export function StatsPage() {
  const tz = timeZone();
  const stats = useQuery({ queryKey: ['stats', tz], queryFn: () => api.stats(tz) });

  if (stats.isPending) return <Loading label="Calculando estatísticas" />;
  if (stats.isError) return <ErrorState error={stats.error} onRetry={() => void stats.refetch()} />;

  const s = stats.data;
  const today = s.forecast[0]?.count ?? 0;
  const week = s.forecast.slice(0, 7).reduce((sum, d) => sum + d.count, 0);
  return (
    <>
      <header className="page-head">
        <div>
          <h1>Estatísticas</h1>
          <p className="muted">Últimos 30 dias, no seu fuso horário.</p>
        </div>
      </header>

      <div className="kpis">
        <section className="card kpi">
          <h2>Retenção</h2>
          <Gauge value={s.retention} />
          <p className="muted small">Acertos em cartões já em revisão. A meta do agendador é 90%.</p>
        </section>
        <section className="card kpi">
          <h2>Revisões</h2>
          <p className="kpi-number num">{s.reviews_30d}</p>
          <p className="muted small">nos últimos 30 dias</p>
        </section>
        <section className="card kpi">
          <h2>Próximos dias</h2>
          <p className="kpi-number num">{today}</p>
          <p className="muted small">para hoje · {week} nos próximos 7 dias</p>
        </section>
        <section className="card kpi">
          <h2>Cartões</h2>
          <ul className="states">
            {STATES.map((state) => (
              <li key={state.key}>
                <span>{state.label}</span>
                <strong className="num">{s.cards_by_state[state.key]}</strong>
              </li>
            ))}
          </ul>
        </section>
      </div>

      <section className="card">
        <h2>Revisões por dia</h2>
        <BarChart
          title="Revisões por dia nos últimos 30 dias"
          description={`Total de ${s.reviews_30d} revisões no período.`}
          data={s.reviews_by_day}
        />
      </section>
      <section className="card">
        <h2>Previsão de revisões</h2>
        <BarChart
          title="Cartões que vencem em cada um dos próximos 14 dias"
          description={`${today} para hoje e ${week} nos próximos 7 dias.`}
          data={s.forecast}
          tone="muted"
        />
      </section>
    </>
  );
}
