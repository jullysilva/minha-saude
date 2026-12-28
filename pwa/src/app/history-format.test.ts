import { describe, expect, it } from 'vitest';
import type { Measurement } from '../contract/types';
import { NOTE_PREVIEW_LENGTH, dayLabel, formatTime, groupByDay, notePreview } from './history-format';

// TZ is America/Sao_Paulo (UTC-3) in the test config.
const NOW = new Date('2026-12-28T15:00:00-03:00');

const reading = (startAt: string, id = startAt): Measurement => ({
  id,
  type: 'weight',
  value: 72,
  startAt,
  source: 'manual',
  updatedAt: startAt,
});

describe('dayLabel', () => {
  it('uses Hoje and Ontem by calendar day, not 24 h windows', () => {
    expect(dayLabel(new Date('2026-12-28T00:05:00-03:00'), NOW)).toBe('Hoje');
    expect(dayLabel(new Date('2026-12-27T23:59:00-03:00'), NOW)).toBe('Ontem');
  });

  it('uses a capitalised weekday and date for older days', () => {
    expect(dayLabel(new Date('2026-12-24T10:00:00-03:00'), NOW)).toBe('Quinta-feira, 24/12');
  });
});

describe('formatTime', () => {
  it('pads hours and minutes', () => {
    expect(formatTime(new Date('2026-12-28T07:05:00-03:00'))).toBe('07:05');
  });
});

describe('groupByDay', () => {
  it('groups by local day and keeps the given order', () => {
    const groups = groupByDay(
      [
        reading('2026-12-28T13:00:00-03:00', 'a'),
        reading('2026-12-28T07:00:00-03:00', 'b'),
        // 01:30 UTC on the 28th is still the 27th in São Paulo.
        reading('2026-12-28T01:30:00Z', 'c'),
      ],
      NOW,
    );
    expect(groups.map((g) => g.label)).toEqual(['Hoje', 'Ontem']);
    expect(groups.map((g) => g.items.map((m) => m.id))).toEqual([['a', 'b'], ['c']]);
  });

  it('returns no groups for no measurements', () => {
    expect(groupByDay([], NOW)).toEqual([]);
  });
});

describe('notePreview', () => {
  it('keeps short notes and truncates long ones with an ellipsis', () => {
    expect(notePreview(undefined)).toBe('');
    expect(notePreview('almoço')).toBe('almoço');
    const long = 'x'.repeat(NOTE_PREVIEW_LENGTH + 5);
    const preview = notePreview(long);
    expect(preview).toHaveLength(NOTE_PREVIEW_LENGTH);
    expect(preview.endsWith('…')).toBe(true);
  });
});
