import type { SyncFile } from '../contract/types';
import type { HealthDatabase } from '../db/database';
import { daysBetween, toOffsetIsoString } from '../domain/time';

export const EXPORT_REMINDER_DAYS = 7;

export async function getOrCreateDeviceId(db: HealthDatabase): Promise<string> {
  const existing = await db.meta.get('deviceId');
  if (existing) return existing.value;
  const deviceId = crypto.randomUUID();
  await db.meta.put({ key: 'deviceId', value: deviceId });
  return deviceId;
}

/**
 * Full snapshot, deleted records included. The desktop import is idempotent,
 * so re-sending everything is safe and keeps the phone stateless about what the PC has.
 */
export async function buildSyncFile(db: HealthDatabase, now: Date = new Date()): Promise<SyncFile> {
  return {
    schemaVersion: 1,
    exportedAt: toOffsetIsoString(now),
    deviceId: await getOrCreateDeviceId(db),
    measurements: await db.measurements.orderBy('updatedAt').toArray(),
  };
}

export function syncFileName(now: Date = new Date()): string {
  const stamp = toOffsetIsoString(now).slice(0, 16).replace(/[-:]/g, '').replace('T', '-');
  return `minha-saude-${stamp}.json`;
}

export async function markExported(db: HealthDatabase, now: Date = new Date()): Promise<void> {
  await db.meta.put({ key: 'lastExportAt', value: toOffsetIsoString(now) });
}

export async function getLastExportAt(db: HealthDatabase): Promise<Date | null> {
  const entry = await db.meta.get('lastExportAt');
  return entry ? new Date(entry.value) : null;
}

/** True when there is data and it was never exported, or the last export is too old. */
export async function isExportOverdue(db: HealthDatabase, now: Date = new Date()): Promise<boolean> {
  if ((await db.measurements.count()) === 0) return false;
  const lastExportAt = await getLastExportAt(db);
  return lastExportAt === null || daysBetween(lastExportAt, now) >= EXPORT_REMINDER_DAYS;
}
