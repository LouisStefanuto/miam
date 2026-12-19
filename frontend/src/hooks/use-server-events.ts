import { useEffect } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { API_BASE } from '@/lib/config';

/**
 * Keeps one Server-Sent Events connection open while signed in, so the server
 * can say "your shares changed" instead of the app asking every few seconds.
 *
 * The event carries no data: it only invalidates the cached queries, which
 * refetch the ones that are on screen. The browser reconnects by itself after
 * a drop; events sent in the meantime are lost, so every reconnection also
 * refetches once.
 */
export function useServerEvents(enabled: boolean) {
  const queryClient = useQueryClient();

  useEffect(() => {
    if (!enabled || typeof EventSource === 'undefined') return;

    const refresh = () => {
      void queryClient.invalidateQueries({ queryKey: ['shares'] });
      void queryClient.invalidateQueries({ queryKey: ['recipes'] });
    };

    // Same origin, so the HttpOnly auth cookie goes along with the request.
    const source = new EventSource(`${API_BASE}/events`);
    let opened = false;
    source.addEventListener('open', () => {
      if (opened) refresh(); // a reconnection: catch up on what was missed
      opened = true;
    });
    source.addEventListener('shares.changed', refresh);

    return () => source.close();
  }, [enabled, queryClient]);
}
