"""In-memory fan-out of share events to the users' open SSE connections.

One broker per process: it only reaches connections held by this process, which
is enough while the backend runs a single worker. To scale out, swap it for an
adapter built on PostgreSQL LISTEN/NOTIFY behind the same port.
"""

import asyncio
import logging
import threading
from collections.abc import AsyncIterator, Iterable
from contextlib import asynccontextmanager
from uuid import UUID

from miam.domain.ports_secondary import ShareEventPublisherPort

logger = logging.getLogger(__name__)

SHARES_CHANGED = "shares.changed"


def _offer(queue: asyncio.Queue[str], event: str) -> None:
    """Queue an event, dropping it if one is already waiting.

    Events only mean "refetch", so two pending ones are worth a single one.
    """
    try:
        queue.put_nowait(event)
    except asyncio.QueueFull:
        pass


class InMemoryEventBroker(ShareEventPublisherPort):
    """Keeps one bounded queue per open connection, grouped by user."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._subscribers: dict[
            UUID, list[tuple[asyncio.AbstractEventLoop, asyncio.Queue[str]]]
        ] = {}

    @asynccontextmanager
    async def subscribe(self, user_id: UUID) -> AsyncIterator[asyncio.Queue[str]]:
        """Register a connection for the duration of the ``async with`` block."""
        entry = (asyncio.get_running_loop(), asyncio.Queue[str](maxsize=1))
        with self._lock:
            self._subscribers.setdefault(user_id, []).append(entry)
        try:
            yield entry[1]
        finally:
            with self._lock:
                connections = self._subscribers.get(user_id, [])
                if entry in connections:
                    connections.remove(entry)
                if not connections:
                    self._subscribers.pop(user_id, None)

    def shares_changed(self, user_ids: Iterable[UUID]) -> None:
        # Called from sync routes, which FastAPI runs in a worker thread: the
        # queues belong to the event loop, so hand the event over to it.
        for user_id in set(user_ids):
            with self._lock:
                connections = list(self._subscribers.get(user_id, []))
            for loop, queue in connections:
                try:
                    loop.call_soon_threadsafe(_offer, queue, SHARES_CHANGED)
                except RuntimeError:  # loop already closed
                    logger.debug("Dropped event for a closed connection")
