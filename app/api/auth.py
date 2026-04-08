import logging

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.google import verify_google_token
from app.auth.jwt import (
    create_token_pair,
    decode_refresh_token,
    get_current_user_id,
)
from app.config import Settings, get_settings
from app.database import get_db
from app.repositories.user_repo import get_user_by_id, upsert_google_user
from app.schemas.auth import (
    AuthResponse,
    GoogleLoginRequest,
    RefreshTokenRequest,
    TokenPair,
    UserOut,
)

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post(
    "/google",
    response_model=AuthResponse,
    status_code=status.HTTP_200_OK,
    summary="Authenticate with a Google ID token",
)
async def google_login(
    body: GoogleLoginRequest,
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthResponse:
    """
    Exchange a Google ID token (from the frontend) for an app JWT pair.

    Flow:
    1. Verify the Google token server-side.
    2. Upsert the user record in the database.
    3. Return access + refresh tokens and public user data.
    """
    google_data = await verify_google_token(body.token)
    user = await upsert_google_user(db, google_data)
    tokens = create_token_pair(user.id, settings)

    return AuthResponse(user=UserOut.model_validate(user), tokens=tokens)


@router.post(
    "/refresh",
    response_model=TokenPair,
    summary="Exchange a refresh token for a new token pair",
)
async def refresh_tokens(
    body: RefreshTokenRequest,
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> TokenPair:
    """
    Rotate tokens: validate the refresh token, verify the user still exists
    and is active, then issue a fresh access + refresh pair.
    """
    user_id = decode_refresh_token(body.refresh_token, settings)

    user = await get_user_by_id(db, user_id)
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or deactivated.",
        )

    return create_token_pair(user.id, settings)


@router.get(
    "/me",
    response_model=UserOut,
    summary="Return the currently authenticated user",
)
async def get_me(
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
) -> UserOut:
    """Protected route — requires a valid Bearer access token."""
    user = await get_user_by_id(db, user_id)
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found.",
        )
    return UserOut.model_validate(user)