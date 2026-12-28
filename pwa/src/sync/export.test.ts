import Ajv2020 from 'ajv/dist/2020';
import addFormats from 'ajv-formats';
import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import schema from '../../../contract/sync-file.schema.json';
import { HealthDatabase } from '../db/database';
import { MeasurementsRepository } from '../db/measurements-repository';
import { DAY_MS } from '../domain/time';
import {
  EXPORT_REMINDER_DAYS,
  buildSyncFile,
  getLastExportAt,
  getOrCreateDeviceId,
  isExportOverdue,
  markExported,
  syncFileName,
} from './export';

const NOW = new Date('2026-12-28T12:00:00Z');

let db: HealthDatabase;
let repository: MeasurementsRepository;

beforeEach(() => {
  db = new HealthDatabase(`test-${crypto.randomUUID()}`);
  repository = new MeasurementsRepository(db, () => NOW);
});

afterEach(async () => {
  await db.delete();
});

describe('buildSyncFile', () => {
  it('produces a file that satisfies the shared JSON Schema', async () => {
    await repository.create({ type: 'glucose', value: 98, context: 'fasting', takenAt: NOW });
    await repository.create({ type: 'weight', value: 72.4, note: 'manhã', takenAt: NOW });
    const removed = await repository.create({ type: 'glucose', value: 110, context: 'bedtime', takenAt: NOW });
    await repository.remove(removed.id);

    const file = await buildSyncFile(db, NOW);

    const ajv = new Ajv2020({ allErrors: true, strict: false });
    addFormats(ajv);
    const validate = ajv.compile(schema);
    expect(validate(file), JSON.stringify(validate.errors)).toBe(true);
    expect(file.measurements).toHaveLength(3);
    expect(file.measurements.some((m) => m.deletedAt)).toBe(true);
  });

  it('keeps the same device id across exports', async () => {
    const first = await buildSyncFile(db, NOW);
    const second = await buildSyncFile(db, NOW);
    expect(second.deviceId).toBe(first.deviceId);
    expect(await getOrCreateDeviceId(db)).toBe(first.deviceId);
  });
});

describe('syncFileName', () => {
  it('uses the local date and time', () => {
    expect(syncFileName(NOW)).toBe('minha-saude-20261228-0900.json');
  });
});

describe('export reminder', () => {
  it('is not overdue when there is nothing to export', async () => {
    expect(await isExportOverdue(db, NOW)).toBe(false);
  });

  it('is overdue when data was never exported', async () => {
    await repository.create({ type: 'weight', value: 72, takenAt: NOW });
    expect(await getLastExportAt(db)).toBeNull();
    expect(await isExportOverdue(db, NOW)).toBe(true);
  });

  it(`becomes overdue ${EXPORT_REMINDER_DAYS} days after the last export`, async () => {
    await repository.create({ type: 'weight', value: 72, takenAt: NOW });
    await markExported(db, NOW);
    const almost = new Date(NOW.getTime() + EXPORT_REMINDER_DAYS * DAY_MS - 1);
    const due = new Date(NOW.getTime() + EXPORT_REMINDER_DAYS * DAY_MS);
    expect(await isExportOverdue(db, almost)).toBe(false);
    expect(await isExportOverdue(db, due)).toBe(true);
  });
});
