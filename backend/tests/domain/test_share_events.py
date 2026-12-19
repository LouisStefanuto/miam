"""The share service tells connected users when their shares change."""

from typing import Any
from unittest.mock import MagicMock, create_autospec
from uuid import uuid4

import pytest

from miam.domain.entities import RecipeShareEntity, ShareRole, ShareStatus
from miam.domain.ports_secondary import (
    RecipeRepositoryPort,
    RecipeShareRepositoryPort,
    ShareEventPublisherPort,
    UserRepositoryPort,
)
from miam.domain.services import RecipeShareService

OWNER, BOB = uuid4(), uuid4()


def _share(status: ShareStatus = ShareStatus.pending) -> RecipeShareEntity:
    return RecipeShareEntity(
        id=uuid4(),
        recipe_id=uuid4(),
        shared_by_user_id=OWNER,
        shared_with_user_id=BOB,
        role=ShareRole.reader,
        status=status,
    )


@pytest.fixture
def share_repo() -> Any:
    return create_autospec(RecipeShareRepositoryPort, instance=True)


@pytest.fixture
def events() -> Any:
    return create_autospec(ShareEventPublisherPort, instance=True)


@pytest.fixture
def service(share_repo: Any, events: MagicMock) -> RecipeShareService:
    return RecipeShareService(
        share_repo,
        create_autospec(UserRepositoryPort, instance=True),
        create_autospec(RecipeRepositoryPort, instance=True),
        events,
    )


def _users(events: MagicMock) -> set[Any]:
    return set(events.shares_changed.call_args.args[0])


def test_sharing_notifies_the_recipient(
    service: RecipeShareService, share_repo: Any, events: MagicMock
) -> None:
    recipe = MagicMock(owner_id=OWNER)
    service.recipe_repo.get_recipe_by_id.return_value = recipe  # type: ignore[attr-defined]
    service.user_repo.get_user_by_email.return_value = MagicMock(id=BOB)  # type: ignore[attr-defined]
    share_repo.get_share_for_recipe_and_user.return_value = None
    share_repo.create_share.return_value = _share()

    service.share_recipe(uuid4(), "bob@example.com", ShareRole.reader, OWNER)

    assert _users(events) == {BOB}


def test_a_failed_share_notifies_nobody(
    service: RecipeShareService, events: MagicMock
) -> None:
    service.recipe_repo.get_recipe_by_id.return_value = None  # type: ignore[attr-defined]

    with pytest.raises(ValueError, match="Recipe not found"):
        service.share_recipe(uuid4(), "bob@example.com", ShareRole.reader, OWNER)

    events.shares_changed.assert_not_called()


@pytest.mark.parametrize("action", ["accept_share", "reject_share"])
def test_answering_an_invitation_notifies_both_sides(
    service: RecipeShareService, share_repo: Any, events: MagicMock, action: str
) -> None:
    share = _share()
    share_repo.get_share_by_id.return_value = share
    share_repo.update_share_status.return_value = share

    getattr(service, action)(share.id, BOB)

    assert _users(events) == {OWNER, BOB}


def test_accept_all_notifies_each_sharer_once(
    service: RecipeShareService, share_repo: Any, events: MagicMock
) -> None:
    share_repo.accept_all_pending_shares.return_value = [_share(), _share()]

    service.accept_all_shares(BOB)

    events.shares_changed.assert_called_once()
    assert _users(events) == {OWNER, BOB}


def test_accept_all_with_nothing_pending_stays_quiet(
    service: RecipeShareService, share_repo: Any, events: MagicMock
) -> None:
    share_repo.accept_all_pending_shares.return_value = []

    service.accept_all_shares(BOB)

    events.shares_changed.assert_not_called()


def test_revoking_a_share_notifies_both_sides(
    service: RecipeShareService, share_repo: Any, events: MagicMock
) -> None:
    share = _share(ShareStatus.accepted)
    share_repo.get_share_by_id.return_value = share
    share_repo.delete_share.return_value = True

    service.remove_share(share.id, OWNER)

    assert _users(events) == {OWNER, BOB}


def test_leaving_a_recipe_notifies_the_owner(
    service: RecipeShareService, share_repo: Any, events: MagicMock
) -> None:
    share_repo.get_share_for_recipe_and_user.return_value = _share(ShareStatus.accepted)
    share_repo.delete_share.return_value = True

    service.leave_recipe(uuid4(), BOB)

    assert _users(events) == {OWNER, BOB}
