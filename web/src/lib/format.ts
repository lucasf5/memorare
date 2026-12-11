const number = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1 });

/** Human label for "due again in N seconds": 1 min, 10 min, 3 d, 2 meses, 1,4 ano. */
export function formatInterval(seconds: number): string {
  const minutes = seconds / 60;
  if (minutes < 1) return 'agora';
  if (minutes < 60) return `${Math.round(minutes)} min`;
  const hours = minutes / 60;
  if (hours < 24) return `${Math.round(hours)} h`;
  const days = hours / 24;
  if (days < 30) return `${Math.round(days)} d`;
  if (days < 365) {
    const months = days / 30;
    return `${number.format(months)} ${months >= 2 ? 'meses' : 'mês'}`;
  }
  const years = days / 365;
  return `${number.format(years)} ${years >= 2 ? 'anos' : 'ano'}`;
}

/** The learner's IANA time zone, so the API groups reviews by their local day. */
export function timeZone(): string {
  try {
    return Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC';
  } catch {
    return 'UTC';
  }
}

const shortDate = new Intl.DateTimeFormat('pt-BR', { day: '2-digit', month: '2-digit', timeZone: 'UTC' });

/** "2026-03-07" → "07/03" (dates from the API are calendar days, not instants). */
export function formatDay(isoDate: string): string {
  return shortDate.format(new Date(`${isoDate}T00:00:00Z`));
}

export const stateLabel: Record<number, string> = {
  0: 'Novo',
  1: 'Aprendendo',
  2: 'Revisão',
  3: 'Reaprendendo',
};
