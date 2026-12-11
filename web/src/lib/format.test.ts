import { formatDay, formatInterval } from './format';

describe('formatInterval', () => {
  it.each([
    [30, 'agora'],
    [60, '1 min'],
    [600, '10 min'],
    [3 * 3600, '3 h'],
    [86400, '1 d'],
    [12 * 86400, '12 d'],
    [45 * 86400, '1,5 mês'],
    [90 * 86400, '3 meses'],
    [365 * 86400, '1 ano'],
    [3 * 365 * 86400, '3 anos'],
  ])('%i s → %s', (seconds, label) => {
    expect(formatInterval(seconds)).toBe(label);
  });
});

describe('formatDay', () => {
  it('formats a calendar day without shifting time zones', () => {
    expect(formatDay('2026-03-07')).toBe('07/03');
    expect(formatDay('2026-12-31')).toBe('31/12');
  });
});
