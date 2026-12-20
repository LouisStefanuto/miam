"""Dependency injection for FastAPI routes."""

from collections.abc import Generator
from uuid import UUID

from fastapi import Cookie, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.orm import Session

from miam.domain.services import (
    AuthService,
    RecipeExportService,
    RecipeImportService,
    RecipeManagementService,
    RecipeShareService,
)
from miam.infra.db.session import SessionLocal
from miam.infra.event_broker import InMemoryEventBroker
from miam.infra.exporter_markdown import MarkdownExporter
from miam.infra.exporter_word import WordExporter
from miam.infra.google_auth import GoogleTokenVerifier
from miam.infra.image_storage import LocalImageStorage
from miam.infra.importer_instagram import InstagramParser
from miam.infra.jwt_handler import JwtTokenHandler
from miam.infra.repositories import (
    RecipeRepository,
    RecipeShareRepository,
    UserRepository,
)


class AuthSettings(BaseSettings):
    """Auth configuration loaded from environment variables."""

    jwt_secret_key: str
    jwt_algorithm: str = "HS256"
    jwt_expiration_minutes: int = 43200  # 30 days
    google_client_id: str

    model_config = SettingsConfigDict(env_file="../.env", extra="ignore")


_security = HTTPBearer(auto_error=False)


def get_db() -> Generator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_auth_settings() -> AuthSettings:
    return AuthSettings()


def _get_jwt_handler(settings: AuthSettings) -> JwtTokenHandler:
    return JwtTokenHandler(
        secret_key=settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
        expiration_minutes=settings.jwt_expiration_minutes,
    )


def get_auth_service(
    db: Session = Depends(get_db),  # noqa: B008
    settings: AuthSettings = Depends(get_auth_settings),  # noqa: B008
) -> AuthService:
    google_verifier = GoogleTokenVerifier(client_id=settings.google_client_id)
    jwt_handler = _get_jwt_handler(settings)
    user_repo = UserRepository(db)
    return AuthService(
        google_verifier=google_verifier,
        jwt_token=jwt_handler,
        user_repository=user_repo,
    )


def get_current_user_id(
    credentials: HTTPAuthorizationCredentials | None = Depends(_security),  # noqa: B008
    miam_auth_token: str | None = Cookie(default=None),  # noqa: B008
    auth_service: AuthService = Depends(get_auth_service),  # noqa: B008
) -> UUID:
    """Extract and validate the JWT from the HttpOnly cookie or Authorization header."""
    token = miam_auth_token or (credentials.credentials if credentials else None)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        return auth_service.validate_token(token)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


def get_stream_user_id(
    credentials: HTTPAuthorizationCredentials | None = Depends(_security),  # noqa: B008
    miam_auth_token: str | None = Cookie(default=None),  # noqa: B008
    settings: AuthSettings = Depends(get_auth_settings),  # noqa: B008
) -> UUID:
    """Authenticate a long-lived stream from the JWT alone.

    Unlike ``get_current_user_id`` this never opens a database session: one
    held for as long as the stream lives would exhaust the connection pool.
    """
    token = miam_auth_token or (credentials.credentials if credentials else None)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        return _get_jwt_handler(settings).decode_access_token(token)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


# One broker for the whole process: connections and publishers must share it.
_event_broker = InMemoryEventBroker()


def get_event_broker() -> InMemoryEventBroker:
    return _event_broker


def get_recipe_management_service(
    db: Session = Depends(get_db),  # noqa: B008
) -> RecipeManagementService:
    repo = RecipeRepository(db)
    image_storage = LocalImageStorage("images")
    share_repo = RecipeShareRepository(db)
    return RecipeManagementService(repo, image_storage, share_repo)


def get_recipe_share_service(
    db: Session = Depends(get_db),  # noqa: B008
) -> RecipeShareService:
    share_repo = RecipeShareRepository(db)
    user_repo = UserRepository(db)
    recipe_repo = RecipeRepository(db)
    return RecipeShareService(share_repo, user_repo, recipe_repo, _event_broker)


def get_recipe_export_service(
    db: Session = Depends(get_db),  # noqa: B008
) -> RecipeExportService:
    repo = RecipeRepository(db)
    image_storage = LocalImageStorage("images")
    word_exporter = WordExporter(image_storage=image_storage)
    markdown_exporter = MarkdownExporter(image_storage=image_storage)
    return RecipeExportService(repo, word_exporter, markdown_exporter)


def get_recipe_import_service(
    db: Session = Depends(get_db),  # noqa: B008
) -> RecipeImportService:
    return RecipeImportService(
        instagram_parser=InstagramParser(),
        recipe_repo=RecipeRepository(db),
    )
