"""Tests for the in-memory event broker."""

import asyncio
from uuid import uuid4

import pytest

from miam.infra.event_broker import SHARES_CHANGED, InMemoryEventBroker


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.mark.anyio
async def test_event_reaches_only_the_target_user() -> None:
    broker = InMemoryEventBroker()
    bob, carol = uuid4(), uuid4()
    async with (
        broker.subscribe(bob) as bob_queue,
        broker.subscribe(carol) as carol_queue,
    ):
        broker.shares_changed([bob])
        assert await asyncio.wait_for(bob_queue.get(), 1) == SHARES_CHANGED
        await asyncio.sleep(0)
        assert carol_queue.empty()


@pytest.mark.anyio
async def test_every_connection_of_a_user_is_notified() -> None:
    broker = InMemoryEventBroker()
    bob = uuid4()
    async with broker.subscribe(bob) as phone, broker.subscribe(bob) as laptop:
        broker.shares_changed([bob])
        assert await asyncio.wait_for(phone.get(), 1) == SHARES_CHANGED
        assert await asyncio.wait_for(laptop.get(), 1) == SHARES_CHANGED


@pytest.mark.anyio
async def test_pending_events_are_coalesced() -> None:
    broker = InMemoryEventBroker()
    bob = uuid4()
    async with broker.subscribe(bob) as queue:
        broker.shares_changed([bob])
        broker.shares_changed([bob])
        await asyncio.sleep(0)
        assert queue.qsize() == 1


@pytest.mark.anyio
async def test_publish_from_another_thread() -> None:
    broker = InMemoryEventBroker()
    bob = uuid4()
    async with broker.subscribe(bob) as queue:
        await asyncio.to_thread(broker.shares_changed, [bob])
        assert await asyncio.wait_for(queue.get(), 1) == SHARES_CHANGED


@pytest.mark.anyio
async def test_unsubscribed_connection_is_forgotten() -> None:
    broker = InMemoryEventBroker()
    bob = uuid4()
    async with broker.subscribe(bob):
        pass
    broker.shares_changed([bob])  # no one listening: must not raise
    assert bob not in broker._subscribers  # noqa: SLF001
