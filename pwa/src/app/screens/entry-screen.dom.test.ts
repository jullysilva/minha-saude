// @vitest-environment happy-dom
import 'fake-indexeddb/auto';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { HealthDatabase } from '../../db/database';
import { MeasurementsRepository } from '../../db/measurements-repository';
import { DAY_MS } from '../../domain/time';
import { markExported } from '../../sync/export';
import { type EntryScreenDeps, renderEntryScreen } from './entry-screen';

// 08:00 in São Paulo: inside the fasting suggestion window.
const MORNING = new Date('2026-12-28T11:00:00Z');
// 15:00 in São Paulo: no suggestion.
const AFTERNOON = new Date('2026-12-28T18:00:00Z');

let container: HTMLElement;
let db: HealthDatabase;
let clock: Date;
let deps: EntryScreenDeps;

const $ = <T extends Element>(selector: string) => container.querySelector<T>(selector)!;
const valueInput = () => $<HTMLInputElement>('#entry-value');
const contextField = () => $<HTMLFieldSetElement>('[data-context-field]');
const checkedContext = () => container.querySelector<HTMLInputElement>('input[name="context"]:checked')?.value;
const errorsText = () => $<HTMLElement>('[data-errors]').textContent;
const statusText = () => $<HTMLElement>('[data-status]').textContent;

function chooseType(type: 'glucose' | 'weight') {
  const input = $<HTMLInputElement>(`input[name="type"][value="${type}"]`);
  input.checked = true;
  input.dispatchEvent(new Event('change', { bubbles: true }));
}

function chooseContext(context: string) {
  $<HTMLInputElement>(`input[name="context"][value="${context}"]`).checked = true;
}

async function submit() {
  $<HTMLFormElement>('form').dispatchEvent(new Event('submit', { cancelable: true }));
  await vi.waitFor(() => expect(errorsText() || statusText()).toBeTruthy());
}

async function render(now: Date = MORNING) {
  clock = now;
  await renderEntryScreen(container, deps);
}

beforeEach(() => {
  document.body.innerHTML = '<main id="outlet"></main>';
  container = document.querySelector('#outlet')!;
  db = new HealthDatabase(`test-${crypto.randomUUID()}`);
  deps = { db, repository: new MeasurementsRepository(db, () => clock), now: () => clock };
});

afterEach(async () => {
  await db.delete();
});

describe('initial state', () => {
  it('starts on glucose with the value focused and the time set to now', async () => {
    await render();
    expect($<HTMLInputElement>('input[name="type"]:checked').value).toBe('glucose');
    expect(document.activeElement).toBe(valueInput());
    expect($<HTMLInputElement>('#entry-taken-at').value).toBe('2026-12-28T08:00');
    expect($('#entry-unit').textContent).toBe('mg/dL');
  });

  it('pre-selects fasting in the morning and nothing in the afternoon', async () => {
    await render(MORNING);
    expect(checkedContext()).toBe('fasting');
    await render(AFTERNOON);
    expect(checkedContext()).toBeUndefined();
  });

  it('restores the last used type', async () => {
    await db.meta.put({ key: 'lastEntryType', value: 'weight' });
    await render();
    expect($<HTMLInputElement>('input[name="type"]:checked').value).toBe('weight');
    expect(contextField().hidden).toBe(true);
  });

  it('ignores an unknown stored type', async () => {
    await db.meta.put({ key: 'lastEntryType', value: 'steps' });
    await render();
    expect($<HTMLInputElement>('input[name="type"]:checked').value).toBe('glucose');
  });
});

describe('switching type', () => {
  it('hides context and changes the unit for weight, and remembers the choice', async () => {
    await render();
    chooseType('weight');
    expect(contextField().hidden).toBe(true);
    expect(contextField().disabled).toBe(true);
    expect($('#entry-unit').textContent).toBe('kg');
    await vi.waitFor(async () => expect((await db.meta.get('lastEntryType'))?.value).toBe('weight'));
  });
});

describe('saving', () => {
  it('saves a glucose reading with its context and resets for the next one', async () => {
    await render();
    valueInput().value = '98';
    await submit();

    expect(statusText()).toBe('Salvo: glicemia de 98 mg/dL.');
    const [saved] = await db.measurements.toArray();
    expect(saved).toMatchObject({ type: 'glucose', value: 98, context: 'fasting', startAt: '2026-12-28T08:00:00-03:00' });
    expect(valueInput().value).toBe('');
    expect(document.activeElement).toBe(valueInput());
  });

  it('accepts a comma decimal for weight and stores the note', async () => {
    await render();
    chooseType('weight');
    valueInput().value = '72,4';
    $<HTMLTextAreaElement>('#entry-note').value = 'após o café';
    await submit();

    expect(statusText()).toBe('Salvo: peso de 72,4 kg.');
    const [saved] = await db.measurements.toArray();
    expect(saved).toMatchObject({ type: 'weight', value: 72.4, note: 'após o café' });
    expect(saved).not.toHaveProperty('context');
  });

  it('uses the edited time', async () => {
    await render(AFTERNOON);
    valueInput().value = '140';
    chooseContext('post_meal');
    $<HTMLInputElement>('#entry-taken-at').value = '2026-12-28T13:10';
    await submit();
    expect((await db.measurements.toArray())[0]?.startAt).toBe('2026-12-28T13:10:00-03:00');
  });

  it('saves once when Salvar is tapped twice quickly', async () => {
    await render();
    valueInput().value = '98';
    const button = $<HTMLButtonElement>('button[type="submit"]');
    $<HTMLFormElement>('form').dispatchEvent(new Event('submit', { cancelable: true }));
    expect(button.disabled).toBe(true);
    $<HTMLFormElement>('form').dispatchEvent(new Event('submit', { cancelable: true }));
    await vi.waitFor(() => expect(statusText()).toBeTruthy());

    expect(await db.measurements.count()).toBe(1);
    expect(button.disabled).toBe(false);
  });

  it('re-enables Salvar after a failed save', async () => {
    await render();
    vi.spyOn(deps.repository, 'create').mockRejectedValueOnce(new Error('quota'));
    valueInput().value = '98';
    await submit();
    expect(errorsText()).toBe('Não foi possível salvar. Tente de novo.');
    expect($<HTMLButtonElement>('button[type="submit"]').disabled).toBe(false);
  });
});

describe('validation', () => {
  it('asks for context when none is suggested or chosen', async () => {
    await render(AFTERNOON);
    valueInput().value = '120';
    await submit();
    expect(errorsText()).toContain('Escolha o contexto da medição.');
    expect(await db.measurements.count()).toBe(0);
  });

  it('flags implausible and non-numeric values', async () => {
    await render();
    valueInput().value = '980';
    await submit();
    expect(errorsText()).toContain('fora da faixa plausível');
    expect(valueInput().getAttribute('aria-invalid')).toBe('true');

    valueInput().value = 'abc';
    await submit();
    expect(errorsText()).toContain('Informe um valor numérico.');
  });

  it('rejects a future time', async () => {
    await render();
    valueInput().value = '98';
    $<HTMLInputElement>('#entry-taken-at').value = '2026-12-29T08:00';
    await submit();
    expect(errorsText()).toContain('A data não pode estar no futuro.');
  });

  it('shows a generic message when storage fails', async () => {
    await render();
    vi.spyOn(deps.repository, 'create').mockRejectedValueOnce(new Error('quota'));
    valueInput().value = '98';
    await submit();
    expect(errorsText()).toBe('Não foi possível salvar. Tente de novo.');
  });

  it('shows repository validation errors', async () => {
    const { EntryValidationError } = await import('../../db/measurements-repository');
    await render();
    vi.spyOn(deps.repository, 'create').mockRejectedValueOnce(new EntryValidationError(['Erro do repositório.']));
    valueInput().value = '98';
    await submit();
    expect(errorsText()).toBe('Erro do repositório.');
  });
});

describe('export reminder banner', () => {
  const banner = () => $<HTMLElement>('[data-export-banner]');

  it('is hidden when there is nothing to export', async () => {
    await render();
    expect(banner().hidden).toBe(true);
  });

  it('appears after the first unsaved-to-PC entry', async () => {
    await render();
    valueInput().value = '98';
    await submit();
    await vi.waitFor(() => expect(banner().hidden).toBe(false));
    expect(banner().textContent).toContain('Você ainda não exportou seus registros.');
  });

  it('shows how long ago the last export was', async () => {
    await deps.repository.create({ type: 'weight', value: 72, takenAt: MORNING });
    await markExported(db, new Date(MORNING.getTime() - 9 * DAY_MS));
    await render();
    expect(banner().hidden).toBe(false);
    expect(banner().textContent).toContain('Última exportação há 9 dias.');
  });
});
