import { useEffect, useRef } from 'react';

const MAX_BACKOFF_MS = 30000;

export function useAdaptivePoll({
  enabled,
  run,
  getBaseInterval,
  deps = [],
  onState,
}) {
  const runRef = useRef(run);
  const baseRef = useRef(getBaseInterval);
  const onStateRef = useRef(onState);

  runRef.current = run;
  baseRef.current = getBaseInterval;
  onStateRef.current = onState;

  useEffect(() => {
    if (!enabled) return undefined;

    let cancelled = false;
    let timerId = null;
    let failureCount = 0;

    const schedule = (delayMs) => {
      timerId = window.setTimeout(tick, delayMs);
    };

    const tick = async () => {
      if (cancelled) return;
      onStateRef.current?.({ mode: 'syncing', failureCount, intervalMs: 0 });

      try {
        await runRef.current();
        failureCount = 0;
        const nextMs = baseRef.current();
        onStateRef.current?.({
          mode: 'live',
          failureCount,
          intervalMs: nextMs,
          lastSync: new Date().toLocaleTimeString(),
        });
        schedule(nextMs);
      } catch (error) {
        failureCount += 1;
        const baseMs = baseRef.current();
        const nextMs = Math.min(baseMs * (2 ** failureCount), MAX_BACKOFF_MS);
        onStateRef.current?.({
          mode: 'error',
          failureCount,
          intervalMs: nextMs,
          error,
        });
        schedule(nextMs);
      }
    };

    tick();

    return () => {
      cancelled = true;
      if (timerId) window.clearTimeout(timerId);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [enabled, ...deps]);
}
