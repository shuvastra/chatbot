import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User

logger = logging.getLogger(__name__)


async def get_user_by_id(db: AsyncSession, user_id: str) -> User | None:
    result = await db.execute(select(User).where(User.id == user_id))
    return result.scalar_one_or_none()


async def get_user_by_email(db: AsyncSession, email: str) -> User | None:
    result = await db.execute(select(User).where(User.email == email))
    return result.scalar_one_or_none()


async def get_user_by_google_sub(db: AsyncSession, sub: str) -> User | None:
    result = await db.execute(select(User).where(User.google_sub == sub))
    return result.scalar_one_or_none()


async def upsert_google_user(db: AsyncSession, google_data: dict) -> User:
    """
    Find an existing user by google_sub or email, create one if absent.
    Updates name/picture on every login to keep profile data fresh.
    """
    user = await get_user_by_google_sub(db, google_data["sub"])

    if user is None:
        # Fallback: same email registered via a different method
        user = await get_user_by_email(db, google_data["email"])

    if user is None:
        user = User(
            email=google_data["email"],
            name=google_data.get("name"),
            picture=google_data.get("picture"),
            google_sub=google_data["sub"],
        )
        db.add(user)
        logger.info("Created new user: %s", google_data["email"])
    else:
        # Keep profile info in sync with Google
        user.name = google_data.get("name", user.name)
        user.picture = google_data.get("picture", user.picture)
        if user.google_sub is None:
            user.google_sub = google_data["sub"]
        logger.info("Existing user logged in: %s", user.email)

    await db.flush()   # assigns id before commit
    return user