import type { Measurement } from '../contract/types';

export interface DayGroup {
  key: string; // YYYY-MM-DD in local time
  label: string;
  items: Measurement[];
}

const pad = (value: number): string => String(value).padStart(2, '0');

function localDayKey(date: Date): string {
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

/** Calendar-day difference in local time (not 24 h windows). */
function calendarDaysBetween(earlier: Date, later: Date): number {
  const a = new Date(earlier.getFullYear(), earlier.getMonth(), earlier.getDate());
  const b = new Date(later.getFullYear(), later.getMonth(), later.getDate());
  return Math.round((b.getTime() - a.getTime()) / 86_400_000);
}

const weekdayFormat = new Intl.DateTimeFormat('pt-BR', { weekday: 'long' });
const shortDateFormat = new Intl.DateTimeFormat('pt-BR', { day: '2-digit', month: '2-digit' });

export function dayLabel(day: Date, now: Date): string {
  const diff = calendarDaysBetween(day, now);
  if (diff === 0) return 'Hoje';
  if (diff === 1) return 'Ontem';
  const weekday = weekdayFormat.format(day);
  return `${weekday.charAt(0).toUpperCase()}${weekday.slice(1)}, ${shortDateFormat.format(day)}`;
}

export function formatTime(date: Date): string {
  return `${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

/** Groups newest-first measurements by local calendar day, keeping their order. */
export function groupByDay(measurements: Measurement[], now: Date): DayGroup[] {
  const groups: DayGroup[] = [];
  for (const measurement of measurements) {
    const takenAt = new Date(measurement.startAt);
    const key = localDayKey(takenAt);
    const last = groups.at(-1);
    if (last?.key === key) {
      last.items.push(measurement);
    } else {
      groups.push({ key, label: dayLabel(takenAt, now), items: [measurement] });
    }
  }
  return groups;
}

export const NOTE_PREVIEW_LENGTH = 40;

export function notePreview(note: string | undefined): string {
  if (!note) return '';
  return note.length > NOTE_PREVIEW_LENGTH ? `${note.slice(0, NOTE_PREVIEW_LENGTH - 1)}…` : note;
}
