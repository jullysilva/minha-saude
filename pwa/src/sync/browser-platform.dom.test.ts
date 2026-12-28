// @vitest-environment happy-dom
import { afterEach, describe, expect, it, vi } from 'vitest';
import { browserPlatform } from './deliver';

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

describe('browserPlatform', () => {
  it('reports no file sharing when navigator.canShare is missing', () => {
    vi.stubGlobal('navigator', {});
    expect(browserPlatform.canShareFiles([new File(['{}'], 'a.json')])).toBe(false);
  });

  it('asks navigator.canShare and delegates share', async () => {
    const share = vi.fn().mockResolvedValue(undefined);
    vi.stubGlobal('navigator', { canShare: () => true, share });
    const files = [new File(['{}'], 'a.json')];
    expect(browserPlatform.canShareFiles(files)).toBe(true);
    await browserPlatform.share({ files });
    expect(share).toHaveBeenCalledWith({ files });
  });

  it('downloads through a temporary object URL and releases it later', () => {
    vi.useFakeTimers();
    const createObjectURL = vi.fn().mockReturnValue('blob:fake');
    const revokeObjectURL = vi.fn();
    vi.stubGlobal('URL', Object.assign(URL, { createObjectURL, revokeObjectURL }));
    const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {});

    browserPlatform.download(new Blob(['{}']), 'export.json');

    expect(click).toHaveBeenCalledOnce();
    expect(revokeObjectURL).not.toHaveBeenCalled();
    vi.advanceTimersByTime(10_000);
    expect(revokeObjectURL).toHaveBeenCalledWith('blob:fake');
  });
});
