import type { Measurement } from '../contract/types';
import { DAY_MS, toOffsetIsoString } from '../domain/time';
import { type EntryDraft, validateEntry } from '../domain/validation';
import type { HealthDatabase } from './database';

export class EntryValidationError extends Error {
  readonly errors: string[];

  constructor(errors: string[]) {
    super(errors.join(' '));
    this.name = 'EntryValidationError';
    this.errors = errors;
  }
}

export interface NewEntry extends EntryDraft {
  takenAt: Date;
}

function assertValid(draft: EntryDraft): void {
  const errors = validateEntry(draft);
  if (errors.length > 0) throw new EntryValidationError(errors);
}

function cleanNote(note: string | undefined): string | undefined {
  const trimmed = note?.trim();
  return trimmed ? trimmed : undefined;
}

export class MeasurementsRepository {
  private readonly db: HealthDatabase;
  private readonly now: () => Date;

  constructor(db: HealthDatabase, now: () => Date = () => new Date()) {
    this.db = db;
    this.now = now;
  }

  async create(entry: NewEntry): Promise<Measurement> {
    assertValid(entry);
    const measurement: Measurement = {
      id: crypto.randomUUID(),
      type: entry.type,
      value: entry.value,
      startAt: toOffsetIsoString(entry.takenAt),
      source: 'manual',
      ...(entry.type === 'glucose' && { context: entry.context }),
      ...(cleanNote(entry.note) && { note: cleanNote(entry.note) }),
      updatedAt: toOffsetIsoString(this.now()),
    };
    await this.db.measurements.add(measurement);
    return measurement;
  }

  async update(id: string, changes: Partial<NewEntry>): Promise<Measurement> {
    const current = await this.getActive(id);
    const draft: EntryDraft = {
      type: current.type,
      value: changes.value ?? current.value,
      context: changes.context ?? current.context,
      note: changes.note !== undefined ? changes.note : current.note,
    };
    assertValid(draft);

    const updated: Measurement = {
      ...current,
      value: draft.value,
      startAt: changes.takenAt ? toOffsetIsoString(changes.takenAt) : current.startAt,
      updatedAt: toOffsetIsoString(this.now()),
    };
    if (draft.context) updated.context = draft.context;
    const note = cleanNote(draft.note);
    if (note) updated.note = note;
    else delete updated.note;

    await this.db.measurements.put(updated);
    return updated;
  }

  /** Soft delete: the record stays so the deletion travels in the next export. */
  async remove(id: string): Promise<void> {
    const current = await this.getActive(id);
    const stamp = toOffsetIsoString(this.now());
    await this.db.measurements.put({ ...current, deletedAt: stamp, updatedAt: stamp });
  }

  /**
   * Active (not deleted) records taken in the last `days` days, newest first.
   * Same-minute readings tie on startAt: the latest saved comes first, then id, so
   * the order never depends on the random ids. Timestamps compare as instants.
   */
  async listRecent(days: number): Promise<Measurement[]> {
    const since = this.now().getTime() - days * DAY_MS;
    const all = await this.db.measurements.toArray();
    return all
      .filter((m) => !m.deletedAt && Date.parse(m.startAt) >= since)
      .sort(
        (a, b) =>
          Date.parse(b.startAt) - Date.parse(a.startAt) ||
          Date.parse(b.updatedAt) - Date.parse(a.updatedAt) ||
          (a.id < b.id ? -1 : a.id > b.id ? 1 : 0),
      );
  }

  private async getActive(id: string): Promise<Measurement> {
    const current = await this.db.measurements.get(id);
    if (!current || current.deletedAt) throw new Error(`Measurement ${id} not found`);
    return current;
  }
}
