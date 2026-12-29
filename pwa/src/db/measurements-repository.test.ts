import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import { DAY_MS } from '../domain/time';
import { HealthDatabase } from './database';
import { EntryValidationError, MeasurementsRepository } from './measurements-repository';

const NOW = new Date('2026-12-28T12:00:00Z');

let db: HealthDatabase;
let clock: Date;
let repository: MeasurementsRepository;

beforeEach(() => {
  db = new HealthDatabase(`test-${crypto.randomUUID()}`);
  clock = NOW;
  repository = new MeasurementsRepository(db, () => clock);
});

afterEach(async () => {
  await db.delete();
});

describe('create', () => {
  it('stores a manual glucose reading with local offset timestamps', async () => {
    const created = await repository.create({
      type: 'glucose',
      value: 98,
      context: 'fasting',
      takenAt: new Date('2026-12-28T10:02:00Z'),
    });
    expect(created).toMatchObject({
      type: 'glucose',
      value: 98,
      context: 'fasting',
      source: 'manual',
      startAt: '2026-12-28T07:02:00-03:00',
      updatedAt: '2026-12-28T09:00:00-03:00',
    });
    expect(await db.measurements.get(created.id)).toEqual(created);
  });

  it('uses the real clock by default', async () => {
    const before = Date.now() - 1_000;
    const created = await new MeasurementsRepository(db).create({ type: 'weight', value: 72, takenAt: NOW });
    expect(Date.parse(created.updatedAt)).toBeGreaterThanOrEqual(before);
  });

  it('trims the note and drops it when blank', async () => {
    const withNote = await repository.create({ type: 'weight', value: 72, note: '  pós-treino ', takenAt: NOW });
    const blank = await repository.create({ type: 'weight', value: 72, note: '   ', takenAt: NOW });
    expect(withNote.note).toBe('pós-treino');
    expect(blank).not.toHaveProperty('note');
  });

  it('never stores context on non-glucose readings', async () => {
    const created = await repository.create({ type: 'weight', value: 72, takenAt: NOW });
    expect(created).not.toHaveProperty('context');
  });

  it('rejects invalid entries without writing', async () => {
    await expect(repository.create({ type: 'glucose', value: 900, takenAt: NOW })).rejects.toBeInstanceOf(
      EntryValidationError,
    );
    expect(await db.measurements.count()).toBe(0);
  });
});

describe('update', () => {
  it('changes value and bumps updatedAt', async () => {
    const created = await repository.create({ type: 'weight', value: 72, takenAt: NOW });
    clock = new Date(NOW.getTime() + 60_000);
    const updated = await repository.update(created.id, { value: 71.5 });
    expect(updated.value).toBe(71.5);
    expect(updated.updatedAt).toBe('2026-12-28T09:01:00-03:00');
    expect(updated.startAt).toBe(created.startAt);
  });

  it('can move the reading time, change context and clear the note', async () => {
    const created = await repository.create({
      type: 'glucose',
      value: 140,
      context: 'post_meal',
      note: 'almoço',
      takenAt: NOW,
    });
    const updated = await repository.update(created.id, {
      context: 'pre_meal',
      note: '',
      takenAt: new Date('2026-12-28T14:30:00Z'),
    });
    expect(updated.context).toBe('pre_meal');
    expect(updated.startAt).toBe('2026-12-28T11:30:00-03:00');
    expect(updated).not.toHaveProperty('note');
  });

  it('validates the merged result', async () => {
    const created = await repository.create({ type: 'weight', value: 72, takenAt: NOW });
    await expect(repository.update(created.id, { value: 720 })).rejects.toBeInstanceOf(EntryValidationError);
    expect((await db.measurements.get(created.id))?.value).toBe(72);
  });

  it('fails for unknown or deleted records', async () => {
    await expect(repository.update('missing', { value: 1 })).rejects.toThrow('not found');
    const created = await repository.create({ type: 'weight', value: 72, takenAt: NOW });
    await repository.remove(created.id);
    await expect(repository.update(created.id, { value: 70 })).rejects.toThrow('not found');
  });
});

describe('remove', () => {
  it('soft deletes so the deletion can be exported', async () => {
    const created = await repository.create({ type: 'weight', value: 72, takenAt: NOW });
    clock = new Date(NOW.getTime() + 5_000);
    await repository.remove(created.id);
    const stored = await db.measurements.get(created.id);
    expect(stored?.deletedAt).toBe('2026-12-28T09:00:05-03:00');
    expect(stored?.updatedAt).toBe(stored?.deletedAt);
  });
});

describe('listRecent', () => {
  it('returns active records inside the window, newest first', async () => {
    const old = await repository.create({ type: 'weight', value: 70, takenAt: new Date(NOW.getTime() - 31 * DAY_MS) });
    const older = await repository.create({ type: 'weight', value: 71, takenAt: new Date(NOW.getTime() - 2 * DAY_MS) });
    const newer = await repository.create({ type: 'weight', value: 72, takenAt: new Date(NOW.getTime() - DAY_MS) });
    const deleted = await repository.create({ type: 'weight', value: 73, takenAt: NOW });
    await repository.remove(deleted.id);

    const ids = (await repository.listRecent(30)).map((m) => m.id);
    expect(ids).toEqual([newer.id, older.id]);
    expect(ids).not.toContain(old.id);
  });

  // Readings typed in the same minute share startAt; ids are random UUIDs, so ties
  // must not fall back to id order or the list reshuffles between sessions.
  it('breaks a startAt tie by the latest save, then by id', async () => {
    const base = await repository.create({ type: 'weight', value: 72, takenAt: NOW });
    await db.measurements.clear();
    const at = (id: string, updatedAt: string) => ({ ...base, id, updatedAt });
    await db.measurements.bulkPut([
      at('a-saved-first', '2026-12-28T09:00:05-03:00'),
      at('b-saved-last', '2026-12-28T09:00:40-03:00'),
      at('c-saved-second', '2026-12-28T09:00:20-03:00'),
      at('d-same-save', '2026-12-28T09:00:20-03:00'),
    ]);

    const ids = (await repository.listRecent(30)).map((m) => m.id);
    expect(ids).toEqual(['b-saved-last', 'c-saved-second', 'd-same-save', 'a-saved-first']);
  });

  it('compares save instants, not strings with different offsets', async () => {
    const base = await repository.create({ type: 'weight', value: 72, takenAt: NOW });
    await db.measurements.clear();
    await db.measurements.bulkPut([
      // 12:00:30Z and 12:00:10Z: as strings the first sorts lower, as instants it is later.
      { ...base, id: 'later', updatedAt: '2026-12-28T09:00:30-03:00' },
      { ...base, id: 'earlier', updatedAt: '2026-12-28T12:00:10+00:00' },
    ]);
    expect((await repository.listRecent(30)).map((m) => m.id)).toEqual(['later', 'earlier']);
  });
});
