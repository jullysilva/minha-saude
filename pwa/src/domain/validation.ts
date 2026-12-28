import rawRanges from '../../../contract/plausible-ranges.json';
import type { GlucoseContext, MetricType } from '../contract/types';

export interface PlausibleRange {
  min: number;
  max: number;
  unit: string;
}

/** Same bounds the desktop applies on import (contract/plausible-ranges.json). */
export const PLAUSIBLE_RANGES = Object.fromEntries(
  Object.entries(rawRanges).filter(([key]) => !key.startsWith('$')),
) as Record<MetricType, PlausibleRange>;

export const NOTE_MAX_LENGTH = 500;

export interface EntryDraft {
  type: MetricType;
  value: number;
  context?: GlucoseContext;
  note?: string;
}

/** Returns user-facing messages (pt-BR); an empty list means the entry is valid. */
export function validateEntry(draft: EntryDraft): string[] {
  const errors: string[] = [];
  const range = PLAUSIBLE_RANGES[draft.type];

  if (!Number.isFinite(draft.value)) {
    errors.push('Informe um valor numérico.');
  } else if (draft.value < range.min || draft.value > range.max) {
    errors.push(`Valor fora da faixa plausível (${range.min} a ${range.max} ${range.unit}).`);
  }

  if (draft.type === 'glucose' && !draft.context) {
    errors.push('Escolha o contexto da medição.');
  }
  if (draft.type !== 'glucose' && draft.context) {
    errors.push('Contexto só se aplica à glicemia.');
  }
  if (draft.note && draft.note.length > NOTE_MAX_LENGTH) {
    errors.push(`A observação pode ter até ${NOTE_MAX_LENGTH} caracteres.`);
  }
  return errors;
}
