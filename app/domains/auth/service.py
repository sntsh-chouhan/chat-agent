import uuid
from datetime import datetime, timedelta, timezone

from fastapi import BackgroundTasks, HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.core.security import (
    create_access_token,
    generate_opaque_token,
    hash_opaque_token,
    hash_password,
    verify_password,
)
from app.domains.auth.models import PasswordResetToken, RefreshToken
from app.domains.auth.schemas import TokenPair
from app.domains.users.models import User
from app.shared.email import send_password_changed_email, send_password_reset_email


def _user_query():
    return select(User).options(selectinload(User.roles), selectinload(User.department))


async def _issue_token_pair(db: AsyncSession, user: User) -> TokenPair:
    access_token = create_access_token(
        user_id=str(user.id),
        email=user.email,
        roles=[r.name for r in user.roles],
        department_id=str(user.department_id) if user.department_id else None,
    )

    raw_refresh_token = generate_opaque_token()
    refresh_token = RefreshToken(
        user_id=user.id,
        token_hash=hash_opaque_token(raw_refresh_token),
        expires_at=datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
    )
    db.add(refresh_token)
    await db.commit()

    return TokenPair(access_token=access_token, refresh_token=raw_refresh_token)


async def login(db: AsyncSession, email: str, password: str) -> TokenPair:
    result = await db.execute(_user_query().where(User.email == email))
    user = result.scalar_one_or_none()

    if user is None or not user.is_active or not verify_password(password, user.hashed_password):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid email or password")

    user.last_login_at = datetime.now(timezone.utc)
    await db.commit()

    return await _issue_token_pair(db, user)


async def refresh_access_token(db: AsyncSession, raw_refresh_token: str) -> TokenPair:
    token_hash = hash_opaque_token(raw_refresh_token)
    result = await db.execute(select(RefreshToken).where(RefreshToken.token_hash == token_hash))
    token = result.scalar_one_or_none()

    now = datetime.now(timezone.utc)
    if token is None or token.revoked_at is not None or token.expires_at < now:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired refresh token")

    user_result = await db.execute(_user_query().where(User.id == token.user_id))
    user = user_result.scalar_one_or_none()
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "User not found or inactive")

    token.revoked_at = now
    await db.commit()

    return await _issue_token_pair(db, user)


async def revoke_refresh_token(db: AsyncSession, raw_refresh_token: str) -> None:
    token_hash = hash_opaque_token(raw_refresh_token)
    await db.execute(
        update(RefreshToken)
        .where(RefreshToken.token_hash == token_hash, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=datetime.now(timezone.utc))
    )
    await db.commit()


async def revoke_all_refresh_tokens_for_user(db: AsyncSession, user_id: uuid.UUID) -> None:
    await db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=datetime.now(timezone.utc))
    )
    await db.commit()


async def change_password(
    db: AsyncSession,
    user: User,
    current_password: str,
    new_password: str,
    background_tasks: BackgroundTasks,
) -> None:
    if not verify_password(current_password, user.hashed_password):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Current password is incorrect")

    user.hashed_password = hash_password(new_password)
    user.must_change_password = False
    await db.commit()

    await revoke_all_refresh_tokens_for_user(db, user.id)
    background_tasks.add_task(send_password_changed_email, user.email)


async def initiate_password_reset(db: AsyncSession, email: str, background_tasks: BackgroundTasks) -> None:
    user = await db.scalar(select(User).where(User.email == email))
    if user is None or not user.is_active:
        return

    raw_token = generate_opaque_token()
    reset_token = PasswordResetToken(
        user_id=user.id,
        token_hash=hash_opaque_token(raw_token),
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=settings.RESET_TOKEN_EXPIRE_MINUTES),
    )
    db.add(reset_token)
    await db.commit()

    reset_url = f"{settings.FRONTEND_RESET_PASSWORD_URL}?token={raw_token}"
    background_tasks.add_task(send_password_reset_email, user.email, reset_url)


async def reset_password(
    db: AsyncSession,
    raw_token: str,
    new_password: str,
    background_tasks: BackgroundTasks,
) -> None:
    token_hash = hash_opaque_token(raw_token)
    result = await db.execute(select(PasswordResetToken).where(PasswordResetToken.token_hash == token_hash))
    token = result.scalar_one_or_none()

    now = datetime.now(timezone.utc)
    if token is None or token.used_at is not None or token.expires_at < now:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid or expired reset token")

    user = await db.get(User, token.user_id)
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid or expired reset token")

    user.hashed_password = hash_password(new_password)
    user.must_change_password = False
    token.used_at = now
    await db.commit()

    await revoke_all_refresh_tokens_for_user(db, user.id)
    background_tasks.add_task(send_password_changed_email, user.email)
