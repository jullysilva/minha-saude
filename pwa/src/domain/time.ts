const pad = (value: number): string => String(Math.abs(value)).padStart(2, '0');

/**
 * ISO 8601 with the device's local offset (e.g. 2026-12-28T07:02:00-03:00).
 * `Date.toISOString()` would write UTC ("Z"), losing the wall-clock hour the
 * reading was taken at, which the hour-of-day glucose profile depends on.
 */
export function toOffsetIsoString(date: Date): string {
  const offsetMinutes = -date.getTimezoneOffset();
  const sign = offsetMinutes >= 0 ? '+' : '-';
  const offset = `${sign}${pad(Math.trunc(offsetMinutes / 60))}:${pad(offsetMinutes % 60)}`;
  return (
    `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}` +
    `T${pad(date.getHours())}:${pad(date.getMinutes())}:${pad(date.getSeconds())}${offset}`
  );
}

export const DAY_MS = 24 * 60 * 60 * 1000;

export function daysBetween(from: Date, to: Date): number {
  return Math.floor((to.getTime() - from.getTime()) / DAY_MS);
}
