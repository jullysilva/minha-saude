// @vitest-environment happy-dom
import 'fake-indexeddb/auto';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { HealthDatabase } from '../../db/database';
import { MeasurementsRepository } from '../../db/measurements-repository';
import { DAY_MS } from '../../domain/time';
import type { DeliveryPlatform } from '../../sync/deliver';
import { getLastExportAt, markExported } from '../../sync/export';
import { type ExportScreenDeps, renderExportScreen } from './export-screen';

const NOW = new Date('2026-12-28T12:00:00Z');

let container: HTMLElement;
let db: HealthDatabase;
let repository: MeasurementsRepository;
let platform: DeliveryPlatform;
let deps: ExportScreenDeps;

const $ = <T extends Element>(selector: string) => container.querySelector<T>(selector)!;
const button = () => $<HTMLButtonElement>('[data-export-button]');
const text = (selector: string) => $<HTMLElement>(selector).textContent;

async function clickExport() {
  button().click();
  await vi.waitFor(() => expect(text('[data-status]') || text('[data-errors]')).toBeTruthy());
  await vi.waitFor(() => expect(button().disabled).toBe(false));
}

beforeEach(() => {
  document.body.innerHTML = '<main id="outlet"></main>';
  container = document.querySelector('#outlet')!;
  db = new HealthDatabase(`test-${crypto.randomUUID()}`);
  repository = new MeasurementsRepository(db, () => NOW);
  platform = { canShareFiles: () => true, share: vi.fn().mockResolvedValue(undefined), download: vi.fn() };
  deps = { db, now: () => NOW, platform };
});

afterEach(async () => {
  await db.delete();
});

describe('summary', () => {
  it('shows the empty state and disables the button with no records', async () => {
    await renderExportScreen(container, deps);
    expect($<HTMLElement>('[data-empty]').hidden).toBe(false);
    expect(button().disabled).toBe(true);
    expect(text('[data-last-export]')).toBe('Nunca');
    expect($<HTMLElement>('[data-overdue]').hidden).toBe(true);
  });

  it('counts active records and pending deletions', async () => {
    await repository.create({ type: 'weight', value: 72, takenAt: NOW });
    const removed = await repository.create({ type: 'weight', value: 73, takenAt: NOW });
    await repository.remove(removed.id);
    await renderExportScreen(container, deps);
    expect(text('[data-active-count]')).toBe('1');
    expect(text('[data-deleted-count]')).toBe('1');
    expect(button().disabled).toBe(false);
  });

  it('describes when the last export happened and flags an overdue one', async () => {
    await repository.create({ type: 'weight', value: 72, takenAt: NOW });
    await markExported(db, new Date(NOW.getTime() - 8 * DAY_MS));
    await renderExportScreen(container, deps);
    expect(text('[data-last-export]')).toMatch(/^20\/12\/2026.*\(há 8 dias\)$/);
    expect($<HTMLElement>('[data-overdue]').hidden).toBe(false);
  });

  it.each([
    [0, 'hoje'],
    [1, 'há 1 dia'],
  ])('says "%s" days ago as "%s"', async (days, label) => {
    await repository.create({ type: 'weight', value: 72, takenAt: NOW });
    await markExported(db, new Date(NOW.getTime() - days * DAY_MS));
    await renderExportScreen(container, deps);
    expect(text('[data-last-export]')).toContain(`(${label})`);
  });
});

describe('button label', () => {
  it('offers sharing when the device can share files', async () => {
    await renderExportScreen(container, deps);
    expect(button().textContent).toBe('Compartilhar arquivo');
  });

  it('offers a download otherwise', async () => {
    platform.canShareFiles = () => false;
    await renderExportScreen(container, deps);
    expect(button().textContent).toBe('Baixar arquivo');
  });
});

describe('exporting', () => {
  beforeEach(async () => {
    await repository.create({ type: 'glucose', value: 98, context: 'fasting', takenAt: NOW });
    await repository.create({ type: 'weight', value: 72, takenAt: NOW });
  });

  it('shares a named JSON file with every record and marks the export', async () => {
    await renderExportScreen(container, deps);
    await clickExport();

    const [[data]] = vi.mocked(platform.share).mock.calls as [[ShareData]];
    const file = data.files![0]!;
    expect(file.name).toBe('minha-saude-20261228-0900.json');
    expect(JSON.parse(await file.text()).measurements).toHaveLength(2);
    expect(text('[data-status]')).toBe('Arquivo gerado com 2 registros.');
    expect(await getLastExportAt(db)).toEqual(NOW);
    expect(text('[data-last-export]')).toContain('(hoje)');
  });

  it('uses the singular for one record', async () => {
    await db.measurements.clear();
    await repository.create({ type: 'weight', value: 72, takenAt: NOW });
    await renderExportScreen(container, deps);
    await clickExport();
    expect(text('[data-status]')).toBe('Arquivo gerado com 1 registro.');
  });

  it('does not mark the export when the share sheet is dismissed', async () => {
    vi.mocked(platform.share).mockRejectedValueOnce(new DOMException('dismissed', 'AbortError'));
    await renderExportScreen(container, deps);
    await clickExport();
    expect(text('[data-status]')).toBe('Compartilhamento cancelado. Nada foi marcado como exportado.');
    expect(await getLastExportAt(db)).toBeNull();
  });

  it('reports failures and keeps the button usable', async () => {
    vi.mocked(platform.share).mockRejectedValueOnce(new Error('boom'));
    await renderExportScreen(container, deps);
    await clickExport();
    expect(text('[data-errors]')).toBe('Não foi possível gerar o arquivo. Tente de novo.');
    expect(await getLastExportAt(db)).toBeNull();
  });
});
