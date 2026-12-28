import { describe, expect, it } from 'vitest';
import { DAY_MS, daysBetween, toOffsetIsoString } from './time';

describe('toOffsetIsoString', () => {
  it('writes local wall-clock time with the local offset', () => {
    const date = new Date('2026-12-28T10:02:05Z');
    expect(toOffsetIsoString(date)).toBe('2026-12-28T07:02:05-03:00');
  });

  it('round-trips to the same instant', () => {
    const date = new Date('2026-03-01T23:59:59Z');
    expect(Date.parse(toOffsetIsoString(date))).toBe(date.getTime());
  });

  it('writes a positive offset for zones east of UTC', () => {
    const date = new Date('2026-12-28T10:00:00Z');
    date.getTimezoneOffset = () => -330; // UTC+05:30
    expect(toOffsetIsoString(date).endsWith('+05:30')).toBe(true);
  });

  it('pads single-digit fields', () => {
    expect(toOffsetIsoString(new Date('2026-01-02T04:05:06Z'))).toBe('2026-01-02T01:05:06-03:00');
  });
});

describe('daysBetween', () => {
  it('counts whole days only', () => {
    const start = new Date('2026-12-01T00:00:00Z');
    expect(daysBetween(start, new Date(start.getTime() + 7 * DAY_MS - 1))).toBe(6);
    expect(daysBetween(start, new Date(start.getTime() + 7 * DAY_MS))).toBe(7);
  });
});
