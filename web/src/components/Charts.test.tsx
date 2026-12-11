import { render, screen } from '@testing-library/react';
import { BarChart, Gauge } from './Charts';

describe('BarChart', () => {
  it('is an accessible image with one bar per day', () => {
    const { container } = render(
      <BarChart
        title="Revisões por dia"
        description="Últimos 3 dias"
        data={[
          { date: '2026-03-01', count: 0 },
          { date: '2026-03-02', count: 1 },
          { date: '2026-03-03', count: 4 },
        ]}
      />,
    );

    expect(screen.getByRole('img', { name: 'Revisões por dia Últimos 3 dias' })).toBeTruthy();
    expect(container.querySelectorAll('rect.chart-bar')).toHaveLength(3);
    expect(screen.getByText('02/03: 1')).toBeTruthy();
  });

  it('does not repeat axis ticks when the maximum is small', () => {
    const { container } = render(
      <BarChart title="t" description="d" data={[{ date: '2026-03-01', count: 1 }]} />,
    );

    expect(container.querySelectorAll('line.chart-grid')).toHaveLength(2);
  });
});

describe('Gauge', () => {
  it('describes the retention against the target', () => {
    render(<Gauge value={0.93} />);

    expect(screen.getByRole('img', { name: /Retenção de 93%; a meta é 90%/ })).toBeTruthy();
  });

  it('handles missing data', () => {
    render(<Gauge value={null} />);

    expect(screen.getByRole('img', { name: 'Retenção ainda sem dados' })).toBeTruthy();
  });
});
