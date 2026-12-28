/* Generated from contract/sync-file.schema.json by scripts/generate-types.mjs. Do not edit. */

export type MetricType = 'glucose' | 'weight' | 'steps' | 'heart_rate' | 'sleep' | 'spo2' | 'stress' | 'calories';
export type Source = 'manual' | 'cgm_csv' | 'apple_health' | 'gadgetbridge';
export type GlucoseContext = 'fasting' | 'pre_meal' | 'post_meal' | 'bedtime' | 'other';

/**
 * File exported by the phone PWA and imported by the desktop app. One-way: phone -> PC.
 */
export interface SyncFile {
  /**
   * Contract version. Bump on any breaking change.
   */
  schemaVersion: 1;
  exportedAt: string;
  /**
   * Stable id of the exporting device, generated once on first launch.
   */
  deviceId: string;
  measurements: Measurement[];
}
export interface Measurement {
  /**
   * UUID generated on the device that created the record.
   */
  id: string;
  type: MetricType;
  /**
   * Always in the canonical unit: mg/dL, kg, count, bpm, minutes, %, stress score, kcal.
   */
  value: number;
  /**
   * Instant of the reading, or start of an interval. Must carry a timezone offset.
   */
  startAt: string;
  /**
   * End of an interval (e.g. sleep). Omitted for point readings.
   */
  endAt?: string;
  source: Source;
  context?: GlucoseContext;
  note?: string;
  /**
   * Last change. Merge rule: newest updatedAt wins.
   */
  updatedAt: string;
  /**
   * Soft delete marker, so deletions travel with the sync file.
   */
  deletedAt?: string;
}
