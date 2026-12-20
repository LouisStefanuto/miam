import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { renderHook } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import type { ReactNode } from 'react';
import { useServerEvents } from './use-server-events';

class FakeEventSource {
  static instances: FakeEventSource[] = [];
  listeners = new Map<string, () => void>();
  close = vi.fn();
  constructor(public url: string) {
    FakeEventSource.instances.push(this);
  }
  addEventListener(type: string, listener: () => void) {
    this.listeners.set(type, listener);
  }
  emit(type: string) {
    this.listeners.get(type)?.();
  }
}

function setup(enabled: boolean) {
  const queryClient = new QueryClient();
  const invalidate = vi.spyOn(queryClient, 'invalidateQueries').mockResolvedValue();
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
  );
  const view = renderHook(({ on }) => useServerEvents(on), {
    wrapper,
    initialProps: { on: enabled },
  });
  return { invalidate, ...view };
}

beforeEach(() => {
  FakeEventSource.instances = [];
  vi.stubGlobal('EventSource', FakeEventSource);
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('useServerEvents', () => {
  it('opens no connection while signed out', () => {
    setup(false);
    expect(FakeEventSource.instances).toHaveLength(0);
  });

  it('connects to the events endpoint once signed in', () => {
    setup(true);
    expect(FakeEventSource.instances).toHaveLength(1);
    expect(FakeEventSource.instances[0].url).toBe('/api/events');
  });

  it('refetches shares and recipes when the server says they changed', () => {
    const { invalidate } = setup(true);
    FakeEventSource.instances[0].emit('shares.changed');
    expect(invalidate).toHaveBeenCalledWith({ queryKey: ['shares'] });
    expect(invalidate).toHaveBeenCalledWith({ queryKey: ['recipes'] });
  });

  it('does not refetch on the first connection, only on a reconnection', () => {
    const { invalidate } = setup(true);
    const source = FakeEventSource.instances[0];
    source.emit('open');
    expect(invalidate).not.toHaveBeenCalled();
    source.emit('open');
    expect(invalidate).toHaveBeenCalledTimes(2);
  });

  it('closes the connection on sign out', () => {
    const { rerender } = setup(true);
    const source = FakeEventSource.instances[0];
    rerender({ on: false });
    expect(source.close).toHaveBeenCalled();
  });
});
