from datetime import datetime

from pydantic import BaseModel, EmailStr, HttpUrl


# ── Request ──────────────────────────────────────────────────────────────────

class GoogleLoginRequest(BaseModel):
    """Body expected from the frontend after Google Sign-In."""
    token: str  # ID token from Google


class RefreshTokenRequest(BaseModel):
    refresh_token: str


# ── Response ─────────────────────────────────────────────────────────────────

class UserOut(BaseModel):
    id: str
    email: EmailStr
    name: str | None = None
    picture: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class AuthResponse(BaseModel):
    user: UserOut
    tokens: TokenPair