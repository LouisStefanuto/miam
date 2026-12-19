"""Tests for the SSE events route."""

import asyncio
from collections.abc import Generator
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from miam.api.deps import AuthSettings, get_auth_settings
from miam.api.main import app
from miam.api.routes.events import event_stream
from miam.infra.event_broker import InMemoryEventBroker
from miam.infra.jwt_handler import JwtTokenHandler

_SETTINGS = AuthSettings(jwt_secret_key="test-secret", google_client_id="test-client")


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
def stream_client() -> Generator[TestClient]:
    app.dependency_overrides[get_auth_settings] = lambda: _SETTINGS
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_requires_authentication(stream_client: TestClient) -> None:
    assert stream_client.get("/api/events").status_code == 401


def test_rejects_an_invalid_token(stream_client: TestClient) -> None:
    response = stream_client.get(
        "/api/events", headers={"Authorization": "Bearer nonsense"}
    )
    assert response.status_code == 401


def test_a_valid_token_is_accepted_by_the_stream_dependency() -> None:
    from miam.api.deps import get_stream_user_id

    user_id = uuid4()
    token = JwtTokenHandler("test-secret").create_access_token(user_id)
    assert get_stream_user_id(None, token, _SETTINGS) == user_id


@pytest.mark.anyio
async def test_stream_sends_retry_events_and_keepalives() -> None:
    broker = InMemoryEventBroker()
    user_id: UUID = uuid4()
    stream = event_stream(broker, user_id, keepalive_seconds=0.05)

    assert (await anext(stream)).startswith("retry:")
    assert await anext(stream) == ": keepalive\n\n"

    broker.shares_changed([user_id])
    frame = await asyncio.wait_for(anext(stream), 1)
    assert frame == "event: shares.changed\ndata: {}\n\n"

    await stream.aclose()
    assert user_id not in broker._subscribers  # noqa: SLF001
