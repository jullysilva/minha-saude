import type { GlucoseContext } from '../contract/types';

export type EntryType = 'glucose' | 'weight';

export const ENTRY_TYPE_LABELS: Record<EntryType, string> = {
  glucose: 'Glicemia',
  weight: 'Peso',
};

export const ENTRY_TYPE_UNITS: Record<EntryType, string> = {
  glucose: 'mg/dL',
  weight: 'kg',
};

/** Display order follows a typical day. */
export const GLUCOSE_CONTEXT_LABELS: Record<GlucoseContext, string> = {
  fasting: 'Jejum',
  pre_meal: 'Pré-refeição',
  post_meal: 'Pós-refeição',
  bedtime: 'Antes de dormir',
  other: 'Outro',
};

export function formatValue(value: number): string {
  return value.toLocaleString('pt-BR', { maximumFractionDigits: 1 });
}
