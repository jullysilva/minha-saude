import type { GlucoseContext } from '../contract/types';

/** Accepts both "72,4" (pt-BR keyboards) and "72.4". Returns NaN for anything else. */
export function parseDecimal(raw: string): number {
  const normalized = raw.trim().replace(',', '.');
  if (!/^\d+(\.\d+)?$/.test(normalized)) return Number.NaN;
  return Number(normalized);
}

/**
 * Suggests a context only inside unambiguous windows; elsewhere the user must choose.
 * A wrong pre-selected context silently corrupts the per-context averages, so the
 * windows are deliberately narrow.
 */
export function suggestGlucoseContext(at: Date): GlucoseContext | undefined {
  const hour = at.getHours();
  if (hour >= 5 && hour < 10) return 'fasting';
  if (hour >= 21 || hour < 2) return 'bedtime';
  return undefined;
}

/** Small tolerance for clock drift between "now" on screen and the save moment. */
export const FUTURE_TOLERANCE_MS = 5 * 60 * 1000;

export function validateTakenAt(takenAt: Date, now: Date): string[] {
  if (Number.isNaN(takenAt.getTime())) return ['Informe data e hora válidas.'];
  if (takenAt.getTime() > now.getTime() + FUTURE_TOLERANCE_MS) return ['A data não pode estar no futuro.'];
  return [];
}

const pad = (value: number): string => String(value).padStart(2, '0');

/** Value for <input type="datetime-local"> in the device's local time. */
export function toDateTimeLocalValue(date: Date): string {
  return (
    `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}` +
    `T${pad(date.getHours())}:${pad(date.getMinutes())}`
  );
}

/** Parses a datetime-local value as local time (never UTC). */
export function fromDateTimeLocalValue(value: string): Date {
  const match = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})$/.exec(value);
  if (!match) return new Date(Number.NaN);
  const [, year, month, day, hour, minute] = match.map(Number) as [number, number, number, number, number, number];
  return new Date(year, month - 1, day, hour, minute);
}
