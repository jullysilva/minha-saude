import { describe, expect, it } from 'vitest';
import {
  FUTURE_TOLERANCE_MS,
  fromDateTimeLocalValue,
  parseDecimal,
  suggestGlucoseContext,
  toDateTimeLocalValue,
  validateTakenAt,
} from './entry-input';

describe('parseDecimal', () => {
  it.each([
    ['98', 98],
    ['72,4', 72.4],
    ['72.4', 72.4],
    [' 110 ', 110],
  ])('parses "%s"', (raw, expected) => {
    expect(parseDecimal(raw)).toBe(expected);
  });

  it.each(['', 'abc', '7,2,1', '-5', '1e3', '72,'])('rejects "%s"', (raw) => {
    expect(parseDecimal(raw)).toBeNaN();
  });
});

describe('suggestGlucoseContext', () => {
  const at = (hour: number) => new Date(2026, 11, 28, hour, 30);

  it.each([5, 7, 9])('suggests fasting at %i:30', (hour) => {
    expect(suggestGlucoseContext(at(hour))).toBe('fasting');
  });

  it.each([21, 23, 0, 1])('suggests bedtime at %i:30', (hour) => {
    expect(suggestGlucoseContext(at(hour))).toBe('bedtime');
  });

  it.each([2, 4, 10, 13, 17, 20])('leaves the choice to the user at %i:30', (hour) => {
    expect(suggestGlucoseContext(at(hour))).toBeUndefined();
  });
});

describe('validateTakenAt', () => {
  const now = new Date('2026-12-28T12:00:00Z');

  it('accepts past and present times', () => {
    expect(validateTakenAt(new Date('2026-12-27T12:00:00Z'), now)).toEqual([]);
    expect(validateTakenAt(new Date(now.getTime() + FUTURE_TOLERANCE_MS), now)).toEqual([]);
  });

  it('rejects future times beyond the tolerance', () => {
    expect(validateTakenAt(new Date(now.getTime() + FUTURE_TOLERANCE_MS + 1), now)).toEqual([
      'A data não pode estar no futuro.',
    ]);
  });

  it('rejects invalid dates', () => {
    expect(validateTakenAt(new Date(Number.NaN), now)).toEqual(['Informe data e hora válidas.']);
  });
});

describe('datetime-local conversion', () => {
  it('round-trips local time to minute precision', () => {
    const date = new Date(2026, 0, 5, 7, 3);
    expect(toDateTimeLocalValue(date)).toBe('2026-01-05T07:03');
    expect(fromDateTimeLocalValue('2026-01-05T07:03').getTime()).toBe(date.getTime());
  });

  it('returns an invalid date for malformed values', () => {
    expect(fromDateTimeLocalValue('')).toHaveProperty('getTime');
    expect(fromDateTimeLocalValue('2026-01-05').getTime()).toBeNaN();
  });
});
