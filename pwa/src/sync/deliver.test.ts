import { describe, expect, it, vi } from 'vitest';
import type { SyncFile } from '../contract/types';
import { type DeliveryPlatform, deliverFile, pickDeliveryMethod, toJsonFile } from './deliver';

const syncFile: SyncFile = {
  schemaVersion: 1,
  exportedAt: '2026-12-28T09:00:00-03:00',
  deviceId: 'b6f1c2d4-8a3e-4f6b-9c1d-2e5a7b9c0d13',
  measurements: [],
};

function platform(overrides: Partial<DeliveryPlatform> = {}): DeliveryPlatform {
  return {
    canShareFiles: () => true,
    share: vi.fn().mockResolvedValue(undefined),
    download: vi.fn(),
    ...overrides,
  };
}

describe('toJsonFile', () => {
  it('serialises the sync file as pretty JSON', async () => {
    const file = toJsonFile(syncFile, 'export.json');
    expect(file.name).toBe('export.json');
    expect(file.type).toBe('application/json');
    expect(JSON.parse(await file.text())).toEqual(syncFile);
  });
});

describe('pickDeliveryMethod', () => {
  it('prefers the share sheet when files can be shared', () => {
    expect(pickDeliveryMethod(platform(), toJsonFile(syncFile, 'a.json'))).toBe('share');
  });

  it('falls back to download otherwise', () => {
    expect(pickDeliveryMethod(platform({ canShareFiles: () => false }), toJsonFile(syncFile, 'a.json'))).toBe(
      'download',
    );
  });
});

describe('deliverFile', () => {
  const file = toJsonFile(syncFile, 'export.json');

  it('shares the file and reports delivery', async () => {
    const target = platform();
    expect(await deliverFile(target, file)).toBe('delivered');
    expect(target.share).toHaveBeenCalledWith(expect.objectContaining({ files: [file] }));
    expect(target.download).not.toHaveBeenCalled();
  });

  it('downloads when sharing is unavailable', async () => {
    const target = platform({ canShareFiles: () => false });
    expect(await deliverFile(target, file)).toBe('delivered');
    expect(target.download).toHaveBeenCalledWith(file, 'export.json');
  });

  it('reports a dismissed share sheet as cancelled', async () => {
    const target = platform({ share: vi.fn().mockRejectedValue(new DOMException('dismissed', 'AbortError')) });
    expect(await deliverFile(target, file)).toBe('cancelled');
  });

  it('propagates other share failures', async () => {
    const target = platform({ share: vi.fn().mockRejectedValue(new DOMException('blocked', 'NotAllowedError')) });
    await expect(deliverFile(target, file)).rejects.toThrow('blocked');
  });
});
