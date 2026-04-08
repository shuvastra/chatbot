import asyncio
import logging
from functools import partial

from google.auth.transport import requests as google_requests
from google.oauth2 import id_token
from fastapi import HTTPException, status

from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

# Reuse a single requests.Request() — it is thread-safe
_google_request = google_requests.Request()


def _verify_token_sync(token: str) -> dict:
    """
    Synchronous Google token verification.
    Runs in a thread pool to avoid blocking the async event loop.
    """
    return id_token.verify_oauth2_token(
        token,
        _google_request,
        settings.google_client_id,
        clock_skew_in_seconds=10,
    )


async def verify_google_token(token: str) -> dict:
    """
    Verify a Google ID token and return normalised user info.
    Raises HTTP 401 on any verification failure.
    """
    loop = asyncio.get_event_loop()
    try:
        idinfo: dict = await loop.run_in_executor(
            None, partial(_verify_token_sync, token)
        )
    except ValueError as exc:
        logger.warning("Google token verification failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired Google token.",
        ) from exc

    # Extra hardening: confirm the token was issued for our app
    if idinfo.get("aud") != settings.google_client_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token audience mismatch.",
        )

    return {
        "email": idinfo["email"],
        "name": idinfo.get("name"),
        "picture": idinfo.get("picture"),
        "sub": idinfo["sub"],
    }