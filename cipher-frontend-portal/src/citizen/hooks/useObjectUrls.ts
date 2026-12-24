import { useCallback, useEffect, useRef } from 'react';

/**
 * Manages browser `URL.createObjectURL` lifetimes with deterministic cleanup
 * when items are removed, replaced, or when the owning provider unmounts.
 */
export function useObjectUrls() {
  const urlMapRef = useRef<Map<string, string>>(new Map());

  const createUrl = useCallback((key: string, blob: Blob): string => {
    const existing = urlMapRef.current.get(key);
    if (existing) {
      URL.revokeObjectURL(existing);
    }
    const nextUrl = URL.createObjectURL(blob);
    urlMapRef.current.set(key, nextUrl);
    return nextUrl;
  }, []);

  const revokeUrl = useCallback((key: string): void => {
    const existing = urlMapRef.current.get(key);
    if (existing) {
      URL.revokeObjectURL(existing);
      urlMapRef.current.delete(key);
    }
  }, []);

  const revokeAll = useCallback((): void => {
    urlMapRef.current.forEach((url) => {
      URL.revokeObjectURL(url);
    });
    urlMapRef.current.clear();
  }, []);

  useEffect(() => {
    return () => {
      revokeAll();
    };
  }, [revokeAll]);

  return { createUrl, revokeUrl, revokeAll };
}
