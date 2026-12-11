import { useId } from 'react';
import type { DayCount } from '../api/types';
import { formatDay } from '../lib/format';

interface BarChartProps {
  title: string;
  description: string;
  data: DayCount[];
  tone?: 'accent' | 'muted';
}

/** Hand-drawn SVG bar chart: one bar per day, labels every few days, readable by screen readers. */
export function BarChart({ title, description, data, tone = 'accent' }: BarChartProps) {
  const id = useId();
  const width = 640;
  const height = 200;
  const pad = { top: 12, right: 8, bottom: 36, left: 32 };
  const max = Math.max(1, ...data.map((d) => d.count));
  const slot = (width - pad.left - pad.right) / Math.max(data.length, 1);
  const barWidth = Math.max(slot * 0.68, 2);
  const y = (v: number) => pad.top + (height - pad.top - pad.bottom) * (1 - v / max);
  const every = data.length > 20 ? 5 : data.length > 10 ? 2 : 1;
  const ticks = [...new Set([0, Math.ceil(max / 2), max])];

  return (
    <figure className="chart">
      <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-labelledby={`${id}-t ${id}-d`}>
        <title id={`${id}-t`}>{title}</title>
        <desc id={`${id}-d`}>{description}</desc>
        {ticks.map((t) => (
          <g key={t}>
            <line className="chart-grid" x1={pad.left} x2={width - pad.right} y1={y(t)} y2={y(t)} />
            <text className="chart-axis" x={pad.left - 6} y={y(t) + 4} textAnchor="end">
              {t}
            </text>
          </g>
        ))}
        {data.map((d, i) => {
          const x = pad.left + i * slot + (slot - barWidth) / 2;
          return (
            <g key={d.date}>
              <rect
                className={`chart-bar chart-bar-${tone}`}
                x={x}
                y={y(d.count)}
                width={barWidth}
                height={Math.max(y(0) - y(d.count), d.count > 0 ? 1 : 0)}
                rx={2}
              >
                <title>{`${formatDay(d.date)}: ${d.count}`}</title>
              </rect>
              {i % every === 0 && (
                <text className="chart-axis" x={x + barWidth / 2} y={height - 6} textAnchor="middle">
                  {formatDay(d.date)}
                </text>
              )}
            </g>
          );
        })}
      </svg>
    </figure>
  );
}

/** Semicircle gauge for the retention rate, with the 90% target marked. */
export function Gauge({ value, target = 0.9 }: { value: number | null; target?: number }) {
  const id = useId();
  const r = 70;
  const cx = 90;
  const cy = 86;
  const point = (v: number) => {
    const angle = Math.PI * (1 - v);
    return [cx + r * Math.cos(angle), cy - r * Math.sin(angle)] as const;
  };
  const arc = (v: number) => {
    const [x, y] = point(Math.min(Math.max(v, 0.0001), 0.9999));
    return `M ${cx - r} ${cy} A ${r} ${r} 0 0 1 ${x} ${y}`;
  };
  const [tx, ty] = point(target);
  const label = value === null ? 'n/d' : `${Math.round(value * 100)}%`;
  return (
    <svg className="gauge" viewBox="0 0 180 110" role="img" aria-labelledby={`${id}-t`}>
      <title id={`${id}-t`}>
        {value === null ? 'Retenção ainda sem dados' : `Retenção de ${label}; a meta é ${Math.round(target * 100)}%`}
      </title>
      <path className="gauge-track" d={arc(0.9999)} />
      {value !== null && <path className={`gauge-value ${value >= target ? 'is-good' : ''}`} d={arc(value)} />}
      <circle className="gauge-target" cx={tx} cy={ty} r={4} />
      <text className="gauge-label" x={cx} y={cy - 8} textAnchor="middle">
        {label}
      </text>
    </svg>
  );
}
