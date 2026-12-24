import { useEffect, useRef, useState } from 'react';
import { getErrorMessage } from '@/lib/api-client';
import { mobilityService } from '@/services/mobility';

/*
 * Sends the device's real position for a running trip (SM-C1), only while the
 * driver has switched sharing on. Uses the browser Geolocation API; nothing is
 * simulated. At most one position per SEND_EVERY_MS is sent.
 */

export const SEND_EVERY_MS = 15_000;

export type SharingState =
  | { kind: 'off' }
  | { kind: 'waiting' }
  | { kind: 'sharing'; lastSentAt: string }
  | { kind: 'denied' }
  | { kind: 'unsupported' }
  | { kind: 'error'; message: string };

export function useLocationSharing(tripId: string | null, enabled: boolean): SharingState {
  const [state, setState] = useState<SharingState>({ kind: 'off' });
  const lastSent = useRef(0);

  useEffect(() => {
    if (!tripId || !enabled) { setState({ kind: 'off' }); return undefined; }
    if (typeof navigator === 'undefined' || !navigator.geolocation) { setState({ kind: 'unsupported' }); return undefined; }
    setState({ kind: 'waiting' });
    lastSent.current = 0;
    let cancelled = false;
    const watch = navigator.geolocation.watchPosition(
      (pos) => {
        const nowMs = Date.now();
        if (nowMs - lastSent.current < SEND_EVERY_MS) return;
        lastSent.current = nowMs;
        mobilityService.reportLocation(tripId, {
          lat: pos.coords.latitude, lng: pos.coords.longitude, accuracyM: pos.coords.accuracy,
          recordedAt: new Date(pos.timestamp).toISOString(),
        })
          .then(() => { if (!cancelled) setState({ kind: 'sharing', lastSentAt: new Date().toISOString() }); })
          .catch((err: unknown) => { if (!cancelled) setState({ kind: 'error', message: getErrorMessage(err, 'Không gửi được vị trí.') }); });
      },
      (err) => {
        if (cancelled) return;
        setState(err.code === err.PERMISSION_DENIED ? { kind: 'denied' } : { kind: 'error', message: 'Không lấy được vị trí từ thiết bị.' });
      },
      { enableHighAccuracy: true, maximumAge: 10_000, timeout: 30_000 },
    );
    return () => { cancelled = true; navigator.geolocation.clearWatch(watch); };
  }, [tripId, enabled]);

  return state;
}
