import type { SyncFile } from '../contract/types';

export type DeliveryMethod = 'share' | 'download';
export type DeliveryResult = 'delivered' | 'cancelled';

/** Browser capabilities, injected so screens and tests do not touch globals directly. */
export interface DeliveryPlatform {
  canShareFiles: (files: File[]) => boolean;
  share: (data: ShareData) => Promise<void>;
  download: (blob: Blob, fileName: string) => void;
}

export function toJsonFile(syncFile: SyncFile, fileName: string): File {
  return new File([JSON.stringify(syncFile, null, 2)], fileName, { type: 'application/json' });
}

export function pickDeliveryMethod(platform: DeliveryPlatform, probe: File): DeliveryMethod {
  return platform.canShareFiles([probe]) ? 'share' : 'download';
}

/**
 * Hands the file to the OS share sheet, or downloads it where sharing files is unsupported.
 * A dismissed share sheet is "cancelled", so the export reminder is not reset by mistake.
 */
export async function deliverFile(platform: DeliveryPlatform, file: File): Promise<DeliveryResult> {
  if (pickDeliveryMethod(platform, file) === 'download') {
    platform.download(file, file.name);
    return 'delivered';
  }
  try {
    await platform.share({ files: [file], title: 'Minha Saúde — exportação' });
    return 'delivered';
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') return 'cancelled';
    throw error;
  }
}

export const browserPlatform: DeliveryPlatform = {
  canShareFiles: (files) => typeof navigator.canShare === 'function' && navigator.canShare({ files }),
  share: (data) => navigator.share(data),
  download: (blob, fileName) => {
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = fileName;
    link.click();
    // Give the browser time to start the download before releasing the blob.
    setTimeout(() => URL.revokeObjectURL(url), 10_000);
  },
};
