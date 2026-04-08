import logging
from datetime import datetime, timedelta, timezone

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import ExpiredSignatureError, JWTError, jwt

from app.config import Settings, get_settings
from app.schemas.auth import TokenPair

logger = logging.getLogger(__name__)
bearer_scheme = HTTPBearer()

_ACCESS = "access"
_REFRESH = "refresh"


def _create_token(
    subject: str,
    kind: str,
    expires_delta: timedelta,
    settings: Settings,
) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": subject,
        "type": kind,
        "iat": now,
        "exp": now + expires_delta,
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def create_token_pair(user_id: str, settings: Settings) -> TokenPair:
    access = _create_token(
        user_id,
        _ACCESS,
        timedelta(minutes=settings.access_token_expire_minutes),
        settings,
    )
    refresh = _create_token(
        user_id,
        _REFRESH,
        timedelta(days=settings.refresh_token_expire_days),
        settings,
    )
    return TokenPair(access_token=access, refresh_token=refresh)


def _decode(token: str, expected_type: str, settings: Settings) -> dict:
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
        )
    except ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except JWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate token.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    if payload.get("type") != expected_type:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Expected {expected_type} token.",
        )
    return payload


def decode_access_token(token: str, settings: Settings) -> str:
    """Returns user_id from a valid access token."""
    return _decode(token, _ACCESS, settings)["sub"]


def decode_refresh_token(token: str, settings: Settings) -> str:
    """Returns user_id from a valid refresh token."""
    return _decode(token, _REFRESH, settings)["sub"]


# ── FastAPI dependency ────────────────────────────────────────────────────────

async def get_current_user_id(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    settings: Settings = Depends(get_settings),
) -> str:
    """Dependency: extract & validate the Bearer access token → user_id."""
    return decode_access_token(credentials.credentials, settings)