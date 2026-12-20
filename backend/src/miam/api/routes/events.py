"""Server-Sent Events: lets the server tell a client that something changed."""

import asyncio
from collections.abc import AsyncGenerator
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from pydantic_settings import BaseSettings, SettingsConfigDict

from miam.api.deps import get_event_broker, get_stream_user_id
from miam.infra.event_broker import InMemoryEventBroker

router = APIRouter(prefix="/events", tags=["events"])

# Proxies close connections that stay silent for too long (nginx: 60s by
# default), so a comment line goes out regularly.
DEFAULT_KEEPALIVE_SECONDS = 25.0
# Delay before the browser reconnects after a drop, in milliseconds.
DEFAULT_RETRY_MS = 5000


class EventsSettings(BaseSettings):
    """SSE configuration loaded from environment variables."""

    sse_keepalive_seconds: float = DEFAULT_KEEPALIVE_SECONDS
    sse_retry_ms: int = DEFAULT_RETRY_MS

    model_config = SettingsConfigDict(env_file="../.env", extra="ignore")


def get_events_settings() -> EventsSettings:
    return EventsSettings()


async def event_stream(
    broker: InMemoryEventBroker,
    user_id: UUID,
    keepalive_seconds: float = DEFAULT_KEEPALIVE_SECONDS,
    retry_ms: int = DEFAULT_RETRY_MS,
) -> AsyncGenerator[str]:
    """Yield SSE frames for a user until the client goes away.

    Starlette cancels the generator when the client disconnects, which runs the
    ``finally`` of ``subscribe`` and unregisters the connection.
    """
    async with broker.subscribe(user_id) as queue:
        yield f"retry: {retry_ms}\n\n"
        while True:
            try:
                event = await asyncio.wait_for(queue.get(), keepalive_seconds)
            except TimeoutError:
                yield ": keepalive\n\n"
            else:
                yield f"event: {event}\ndata: {{}}\n\n"


@router.get("")
async def stream_events(
    user_id: Annotated[UUID, Depends(get_stream_user_id)],
    broker: Annotated[InMemoryEventBroker, Depends(get_event_broker)],
    settings: Annotated[EventsSettings, Depends(get_events_settings)],
) -> StreamingResponse:
    """Open a stream of events for the current user (``text/event-stream``)."""
    return StreamingResponse(
        content=event_stream(
            broker,
            user_id,
            keepalive_seconds=settings.sse_keepalive_seconds,
            retry_ms=settings.sse_retry_ms,
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            # Tells nginx not to buffer the stream, or events would arrive late.
            "X-Accel-Buffering": "no",
        },
    )
