import { describe, expect, it } from 'vitest';
import schema from '../../../contract/sync-file.schema.json';
import { NOTE_MAX_LENGTH, PLAUSIBLE_RANGES, validateEntry } from './validation';

describe('PLAUSIBLE_RANGES', () => {
  it('covers every metric type in the contract', () => {
    expect(Object.keys(PLAUSIBLE_RANGES).sort()).toEqual([...schema.$defs.MetricType.enum].sort());
  });
});

describe('validateEntry', () => {
  it('accepts a manual glucose reading with context', () => {
    expect(validateEntry({ type: 'glucose', value: 98, context: 'fasting' })).toEqual([]);
  });

  it('accepts the inclusive bounds', () => {
    expect(validateEntry({ type: 'glucose', value: 20, context: 'other' })).toEqual([]);
    expect(validateEntry({ type: 'weight', value: 300 })).toEqual([]);
  });

  it.each([
    ['glucose', 19],
    ['glucose', 601],
    ['weight', 720],
  ] as const)('rejects %s = %d as implausible', (type, value) => {
    const errors = validateEntry({ type, value, context: type === 'glucose' ? 'fasting' : undefined });
    expect(errors).toEqual([expect.stringContaining('fora da faixa')]);
  });

  it('rejects a non-numeric value', () => {
    expect(validateEntry({ type: 'weight', value: Number.NaN })).toEqual(['Informe um valor numérico.']);
  });

  it('requires context for glucose', () => {
    expect(validateEntry({ type: 'glucose', value: 100 })).toEqual(['Escolha o contexto da medição.']);
  });

  it('forbids context for other metrics', () => {
    expect(validateEntry({ type: 'weight', value: 70, context: 'fasting' })).toEqual([
      'Contexto só se aplica à glicemia.',
    ]);
  });

  it('limits the note length', () => {
    const note = 'x'.repeat(NOTE_MAX_LENGTH + 1);
    expect(validateEntry({ type: 'weight', value: 70, note })).toHaveLength(1);
  });

  it('reports every problem at once', () => {
    expect(validateEntry({ type: 'glucose', value: 5 })).toHaveLength(2);
  });
});
