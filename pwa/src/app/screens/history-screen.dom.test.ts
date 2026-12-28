// @vitest-environment happy-dom
import 'fake-indexeddb/auto';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { Measurement } from '../../contract/types';
import { HealthDatabase } from '../../db/database';
import { MeasurementsRepository } from '../../db/measurements-repository';
import type { EditOutcome } from './edit-dialog';
import { type HistoryScreenDeps, renderHistoryScreen } from './history-screen';

const NOW = new Date('2026-12-28T18:00:00Z'); // 15:00 local

let container: HTMLElement;
let db: HealthDatabase;
let repository: MeasurementsRepository;
let openEditor: ReturnType<typeof vi.fn<(m: Measurement) => Promise<EditOutcome>>>;
let deps: HistoryScreenDeps;

const items = () => [...container.querySelectorAll<HTMLButtonElement>('.history-item')];
const dayLabels = () => [...container.querySelectorAll('.history-day-label')].map((h) => h.textContent);
const emptyText = () => container.querySelector<HTMLElement>('[data-empty]')!;

function chooseFilter(value: string) {
  const input = container.querySelector<HTMLInputElement>(`input[name="history-filter"][value="${value}"]`)!;
  input.checked = true;
  input.dispatchEvent(new Event('change', { bubbles: true }));
}

beforeEach(() => {
  document.body.innerHTML = '<main id="outlet"></main>';
  container = document.querySelector('#outlet')!;
  db = new HealthDatabase(`test-${crypto.randomUUID()}`);
  repository = new MeasurementsRepository(db, () => NOW);
  openEditor = vi.fn().mockResolvedValue('cancelled');
  deps = { repository, now: () => NOW, openEditor };
});

afterEach(async () => {
  await db.delete();
});

async function seed() {
  await repository.create({ type: 'glucose', value: 142, context: 'post_meal', note: 'almoço', takenAt: new Date('2026-12-28T16:10:00Z') });
  await repository.create({ type: 'weight', value: 72.4, takenAt: new Date('2026-12-28T10:05:00Z') });
  await repository.create({ type: 'glucose', value: 98, context: 'fasting', takenAt: new Date('2026-12-27T10:00:00Z') });
}

describe('list', () => {
  it('shows an empty message with no records', async () => {
    await renderHistoryScreen(container, deps);
    expect(items()).toHaveLength(0);
    expect(emptyText().hidden).toBe(false);
    expect(emptyText().textContent).toBe('Nenhum registro nos últimos 30 dias.');
  });

  it('groups records by day, newest first, with time, value and details', async () => {
    await seed();
    await renderHistoryScreen(container, deps);
    expect(dayLabels()).toEqual(['Hoje', 'Ontem']);
    expect(items().map((i) => i.querySelector('.history-time')!.textContent)).toEqual(['13:10', '07:05', '07:00']);
    expect(items()[0]!.querySelector('.history-value')!.textContent).toBe('142 mg/dL');
    expect(items()[0]!.querySelector('.history-details')!.textContent).toBe('Pós-refeição · almoço');
    expect(items()[1]!.querySelector('.history-value')!.textContent).toBe('72,4 kg');
    expect(items()[1]!.querySelector('.history-details')).toBeNull();
    expect(items()[0]!.getAttribute('aria-label')).toBe('Glicemia 142 mg/dL às 13:10, Pós-refeição. Editar');
  });

  it('renders notes as text, never as HTML', async () => {
    await repository.create({ type: 'weight', value: 72, note: '<img src=x onerror=alert(1)>', takenAt: NOW });
    await renderHistoryScreen(container, deps);
    expect(container.querySelector('img')).toBeNull();
    expect(items()[0]!.querySelector('.history-details')!.textContent).toContain('<img');
  });

  it('hides deleted records', async () => {
    const removed = await repository.create({ type: 'weight', value: 70, takenAt: NOW });
    await repository.remove(removed.id);
    await renderHistoryScreen(container, deps);
    expect(items()).toHaveLength(0);
  });
});

describe('filter', () => {
  it('filters by type and explains an empty filtered result', async () => {
    await seed();
    await renderHistoryScreen(container, deps);
    chooseFilter('weight');
    await vi.waitFor(() => expect(items()).toHaveLength(1));
    chooseFilter('glucose');
    await vi.waitFor(() => expect(items()).toHaveLength(2));
    chooseFilter('all');
    await vi.waitFor(() => expect(items()).toHaveLength(3));

    await db.measurements.clear();
    await repository.create({ type: 'glucose', value: 100, context: 'other', takenAt: NOW });
    chooseFilter('weight');
    await vi.waitFor(() => expect(emptyText().hidden).toBe(false));
    expect(emptyText().textContent).toBe('Nenhum registro deste tipo no período.');
  });
});

describe('editing', () => {
  it('opens the editor and returns focus to the item when cancelled', async () => {
    await seed();
    await renderHistoryScreen(container, deps);
    items()[1]!.click();
    await vi.waitFor(() => expect(openEditor).toHaveBeenCalledOnce());
    expect(openEditor.mock.calls[0]![0]).toMatchObject({ type: 'weight', value: 72.4 });
    await vi.waitFor(() => expect(document.activeElement).toBe(items()[1]));
  });

  it('refreshes the list and announces a saved edit', async () => {
    await seed();
    await renderHistoryScreen(container, deps);
    openEditor.mockImplementationOnce(async (m) => {
      await repository.update(m.id, { value: 150 });
      return 'saved';
    });
    items()[0]!.click();
    await vi.waitFor(() => expect(items()[0]!.querySelector('.history-value')!.textContent).toBe('150 mg/dL'));
    expect(container.querySelector('[data-status]')!.textContent).toBe('Registro atualizado.');
  });

  it('removes a deleted record and says the deletion will be exported', async () => {
    await seed();
    await renderHistoryScreen(container, deps);
    openEditor.mockImplementationOnce(async (m) => {
      await repository.remove(m.id);
      return 'deleted';
    });
    items()[0]!.click();
    await vi.waitFor(() => expect(items()).toHaveLength(2));
    expect(container.querySelector('[data-status]')!.textContent).toBe(
      'Registro excluído. A exclusão vai na próxima exportação.',
    );
  });

  it('uses the real dialog when no editor is injected', async () => {
    await seed();
    await renderHistoryScreen(container, { repository, now: () => NOW });
    items()[0]!.click();
    await vi.waitFor(() => expect(document.querySelector('dialog.edit-dialog')).not.toBeNull());
    document.querySelector<HTMLButtonElement>('[data-cancel]')!.click();
  });
});
