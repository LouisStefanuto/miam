"""Define how the domain interacts with infrastructure."""

from abc import ABC, abstractmethod
from collections.abc import Iterable
from pathlib import Path
from uuid import UUID

from miam.domain.entities import (
    AuthProvider,
    GoogleUserInfo,
    ImageEntity,
    PaginatedResult,
    RecipeEntity,
    RecipeShareEntity,
    ShareRole,
    ShareStatus,
    UserEntity,
)
from miam.domain.schemas import (
    ImageResponse,
    InstagramResponse,
    ParsedRecipe,
    RecipeCreate,
    RecipeUpdate,
)


class RecipeRepositoryPort(ABC):
    """Secondary port for recipe persistence.

    Abstraction for database operations. The domain doesn't care if it's
    SQLAlchemy, MongoDB, or any other persistence mechanism.
    """

    @abstractmethod
    def add_recipe(self, data: RecipeCreate, owner_id: UUID) -> RecipeEntity:
        """Persist a new recipe and return it as a domain entity."""

    @abstractmethod
    def add_recipes(
        self, data: list[RecipeCreate], owner_id: UUID
    ) -> list[RecipeEntity]:
        """Persist multiple recipes atomically and return them as domain entities."""

    @abstractmethod
    def get_recipe_by_id(self, recipe_id: UUID, user_id: UUID) -> RecipeEntity | None:
        """Retrieve a recipe by ID, scoped to the given user."""

    @abstractmethod
    def search_recipes(
        self,
        user_id: UUID,
        recipe_id: UUID | None = None,
        title: str | None = None,
        category: str | None = None,
        is_veggie: bool | None = None,
        season: str | None = None,
        limit: int | None = None,
        offset: int = 0,
        ownership: str | None = None,
    ) -> PaginatedResult:
        """Query recipes with dynamic filtering and pagination, visible to the given user."""

    @abstractmethod
    def update_recipe(
        self, recipe_id: UUID, data: RecipeUpdate, user_id: UUID
    ) -> RecipeEntity | None:
        """Full replacement of a recipe. Returns None if not found or not owned."""

    @abstractmethod
    def delete_recipe(self, recipe_id: UUID, user_id: UUID) -> bool:
        """Delete a recipe by ID. Returns True if deleted, False if not found/owned."""

    @abstractmethod
    def add_image(
        self,
        recipe_id: UUID,
        user_id: UUID,
        caption: str | None = None,
        display_order: int | None = 0,
    ) -> ImageEntity:
        """Persist an Image record for a recipe owned by user_id."""

    @abstractmethod
    def delete_image(self, image_id: UUID, user_id: UUID) -> bool:
        """Delete an Image record by ID. Returns True if deleted, False if not found/owned."""

    @abstractmethod
    def get_existing_source_raw_contents(
        self, raw_contents: set[str], user_id: UUID
    ) -> set[str]:
        """Return the subset of raw_contents that already exist in recipes visible to user."""

    @abstractmethod
    def image_belongs_to_user(self, image_id: UUID, user_id: UUID) -> bool:
        """Check if an image belongs to a recipe owned by the given user."""


class RecipeShareRepositoryPort(ABC):
    """Secondary port for recipe share persistence."""

    @abstractmethod
    def create_share(
        self,
        recipe_id: UUID,
        shared_by_user_id: UUID,
        shared_with_user_id: UUID,
        role: ShareRole,
    ) -> RecipeShareEntity:
        """Create a new share invitation."""

    @abstractmethod
    def get_share_by_id(self, share_id: UUID) -> RecipeShareEntity | None:
        """Retrieve a share by its ID."""

    @abstractmethod
    def get_pending_shares_for_user(self, user_id: UUID) -> list[RecipeShareEntity]:
        """List all pending share invitations for a user."""

    @abstractmethod
    def get_pending_shares_count(self, user_id: UUID) -> int:
        """Count pending share invitations for a user."""

    @abstractmethod
    def get_shares_for_recipe(self, recipe_id: UUID) -> list[RecipeShareEntity]:
        """List all shares (any status) for a recipe."""

    @abstractmethod
    def get_share_for_recipe_and_user(
        self, recipe_id: UUID, user_id: UUID
    ) -> RecipeShareEntity | None:
        """Get the share record for a specific recipe and user."""

    @abstractmethod
    def update_share_status(
        self, share_id: UUID, status: ShareStatus
    ) -> RecipeShareEntity | None:
        """Update the status of a share invitation."""

    @abstractmethod
    def accept_all_pending_shares(self, user_id: UUID) -> list[RecipeShareEntity]:
        """Accept all pending shares for a user in a single transaction."""

    @abstractmethod
    def delete_share(self, share_id: UUID) -> bool:
        """Delete a share record. Returns True if deleted."""

    @abstractmethod
    def get_user_role_for_recipe(self, recipe_id: UUID, user_id: UUID) -> str | None:
        """Return 'owner', 'editor', 'reader', or None if no access."""


class ImageStoragePort(ABC):
    @abstractmethod
    def add_recipe_image(
        self,
        recipe_id: UUID,
        image: bytes,
        filename: str,
        image_id: UUID,
    ) -> UUID:
        """Add an image to storage and return its image ID."""

    @abstractmethod
    def get_recipe_image(self, image_id: UUID) -> ImageResponse | None:
        """Retrieve image bytes from storage by image ID."""

    @abstractmethod
    def get_recipe_image_path(self, image_id: UUID) -> tuple[Path, str] | None:
        """Resolve the on-disk path and media type of an image without loading bytes.

        Returns ``(path, media_type)`` for streaming the file directly to clients,
        or ``None`` if the image does not exist.
        """

    @abstractmethod
    def delete_image(self, image_id: UUID) -> bool:
        """Delete an image file from storage. Returns True if deleted, False if not found."""


class WordExporterPort(ABC):
    """Secondary port for Word format export."""

    @abstractmethod
    def save(self, recipes: list[RecipeEntity], output_path: str) -> None:
        """Save recipes to a Word file."""

    @abstractmethod
    def to_bytes(self, recipes: list[RecipeEntity]) -> bytes:
        """Serialize recipes to Word binary format."""


class MarkdownExporterPort(ABC):
    """Secondary port for Markdown format export."""

    @abstractmethod
    def save(self, recipes: list[RecipeEntity], output_file: str) -> None:
        """Save recipes to a Markdown file (includes I/O side effect)."""

    @abstractmethod
    def to_string(self, recipes: list[RecipeEntity]) -> str:
        """Serialize recipes to Markdown string format."""

    @abstractmethod
    def to_zip_bytes(self, recipes: list[RecipeEntity]) -> bytes:
        """Serialize recipes to a ZIP archive containing the Markdown file and images."""


class InstagramParserPort(ABC):
    """Secondary port for parsing Instagram export data into recipe schemas."""

    @abstractmethod
    def parse(self, data: InstagramResponse) -> list[ParsedRecipe]:
        """Parse validated Instagram data into recipes with image URLs."""


class UserRepositoryPort(ABC):
    """Secondary port for user persistence."""

    @abstractmethod
    def create_user(
        self,
        email: str,
        display_name: str,
        auth_provider: AuthProvider,
        auth_provider_id: str,
        avatar_url: str | None = None,
    ) -> UserEntity:
        """Create a new user and return the domain entity."""

    @abstractmethod
    def get_user_by_id(self, user_id: UUID) -> UserEntity | None:
        """Retrieve a user by ID."""

    @abstractmethod
    def get_user_by_email(self, email: str) -> UserEntity | None:
        """Retrieve a user by email address."""

    @abstractmethod
    def get_user_by_provider(
        self, auth_provider: AuthProvider, auth_provider_id: str
    ) -> UserEntity | None:
        """Retrieve a user by SSO provider and provider-specific ID."""


class GoogleTokenVerifierPort(ABC):
    """Secondary port for verifying Google ID tokens."""

    @abstractmethod
    def verify(self, id_token: str) -> GoogleUserInfo:
        """Verify a Google ID token and return user info.

        Raises:
            ValueError: If the token is invalid or expired.
        """


class JwtTokenPort(ABC):
    """Secondary port for JWT token operations."""

    @abstractmethod
    def create_access_token(self, user_id: UUID) -> str:
        """Create a JWT access token for the given user ID."""

    @abstractmethod
    def decode_access_token(self, token: str) -> UUID:
        """Decode a JWT access token and return the user ID.

        Raises:
            ValueError: If the token is invalid or expired.
        """


class ShareEventPublisherPort(ABC):
    """Secondary port to tell connected users that their shares changed.

    The event carries no data: it only means "your shares changed, refetch".
    """

    @abstractmethod
    def shares_changed(self, user_ids: Iterable[UUID]) -> None:
        """Notify the given users, if they are connected. Never raises."""
