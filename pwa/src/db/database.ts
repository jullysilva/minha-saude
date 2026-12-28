import Dexie, { type EntityTable } from 'dexie';
import type { Measurement } from '../contract/types';

/** Key-value settings kept on the device. */
export interface MetaEntry {
  key: 'deviceId' | 'lastExportAt' | 'lastEntryType';
  value: string;
}

export class HealthDatabase extends Dexie {
  measurements!: EntityTable<Measurement, 'id'>;
  meta!: EntityTable<MetaEntry, 'key'>;

  constructor(name = 'minha-saude') {
    super(name);
    this.version(1).stores({
      // Primary key first; then indexes used by queries.
      measurements: 'id, type, startAt, updatedAt, [type+startAt]',
      meta: 'key',
    });
  }
}

export const db = new HealthDatabase();
