import { describe, expect, it } from 'vitest';
import { resolveRoute } from './router';
import { routes } from './views';

describe('resolveRoute', () => {
  it.each([
    ['', 'entry'],
    ['#/', 'entry'],
    ['#/historico', 'history'],
    ['#/exportar', 'export'],
  ])('maps "%s" to %s', (hash, name) => {
    expect(resolveRoute(hash, routes).name).toBe(name);
  });

  it('falls back to the entry screen for unknown paths', () => {
    expect(resolveRoute('#/nao-existe', routes).name).toBe('entry');
  });
});
