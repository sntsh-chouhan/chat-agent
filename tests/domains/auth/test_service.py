from datetime import datetime, timedelta, timezone

import pytest
from fastapi import BackgroundTasks, HTTPException
from sqlalchemy import select, update

from app.core.security import hash_opaque_token
from app.domains.auth import service as auth_service
from app.domains.auth.models import PasswordResetToken


async def test_login_success(db_session, admin_user):
    pair = await auth_service.login(db_session, admin_user.email, "AdminPass1!")
    assert pair.access_token
    assert pair.refresh_token


async def test_login_wrong_password_raises_401(db_session, admin_user):
    with pytest.raises(HTTPException) as exc:
        await auth_service.login(db_session, admin_user.email, "wrong")
    assert exc.value.status_code == 401


async def test_login_unknown_email_raises_401(db_session):
    with pytest.raises(HTTPException) as exc:
        await auth_service.login(db_session, "nobody@example.com", "whatever")
    assert exc.value.status_code == 401


async def test_login_inactive_user_raises_401(db_session, admin_user):
    admin_user.is_active = False
    await db_session.commit()

    with pytest.raises(HTTPException) as exc:
        await auth_service.login(db_session, admin_user.email, "AdminPass1!")
    assert exc.value.status_code == 401


async def test_refresh_rotates_token_and_revokes_old(db_session, admin_user):
    pair = await auth_service.login(db_session, admin_user.email, "AdminPass1!")
    new_pair = await auth_service.refresh_access_token(db_session, pair.refresh_token)

    assert new_pair.refresh_token != pair.refresh_token

    with pytest.raises(HTTPException) as exc:
        await auth_service.refresh_access_token(db_session, pair.refresh_token)
    assert exc.value.status_code == 401


async def test_refresh_with_unknown_token_raises_401(db_session):
    with pytest.raises(HTTPException) as exc:
        await auth_service.refresh_access_token(db_session, "not-a-real-token")
    assert exc.value.status_code == 401


async def test_revoke_refresh_token_logout(db_session, admin_user):
    pair = await auth_service.login(db_session, admin_user.email, "AdminPass1!")
    await auth_service.revoke_refresh_token(db_session, pair.refresh_token)

    with pytest.raises(HTTPException):
        await auth_service.refresh_access_token(db_session, pair.refresh_token)


async def test_change_password_wrong_current_raises_401(db_session, admin_user):
    with pytest.raises(HTTPException) as exc:
        await auth_service.change_password(db_session, admin_user, "wrong", "NewPass1!", BackgroundTasks())
    assert exc.value.status_code == 401


async def test_change_password_success_revokes_sessions_and_clears_flag(db_session, admin_user):
    pair = await auth_service.login(db_session, admin_user.email, "AdminPass1!")
    admin_user.must_change_password = True
    await db_session.commit()

    await auth_service.change_password(db_session, admin_user, "AdminPass1!", "NewPass1!", BackgroundTasks())

    assert admin_user.must_change_password is False

    with pytest.raises(HTTPException):
        await auth_service.refresh_access_token(db_session, pair.refresh_token)

    new_pair = await auth_service.login(db_session, admin_user.email, "NewPass1!")
    assert new_pair.access_token


async def test_forgot_password_silent_for_unknown_email(db_session):
    await auth_service.initiate_password_reset(db_session, "nobody@example.com", BackgroundTasks())

    result = await db_session.execute(select(PasswordResetToken))
    assert result.scalar_one_or_none() is None


async def test_forgot_password_creates_token_for_known_user(db_session, admin_user):
    await auth_service.initiate_password_reset(db_session, admin_user.email, BackgroundTasks())

    result = await db_session.execute(
        select(PasswordResetToken).where(PasswordResetToken.user_id == admin_user.id)
    )
    token = result.scalar_one()
    assert token.used_at is None


async def test_reset_password_with_valid_token(db_session, admin_user, monkeypatch):
    monkeypatch.setattr(auth_service, "generate_opaque_token", lambda: "fixed-raw-token")
    await auth_service.initiate_password_reset(db_session, admin_user.email, BackgroundTasks())

    await auth_service.reset_password(db_session, "fixed-raw-token", "BrandNewPass1!", BackgroundTasks())

    pair = await auth_service.login(db_session, admin_user.email, "BrandNewPass1!")
    assert pair.access_token


async def test_reset_password_rejects_reused_token(db_session, admin_user, monkeypatch):
    monkeypatch.setattr(auth_service, "generate_opaque_token", lambda: "fixed-raw-token-2")
    await auth_service.initiate_password_reset(db_session, admin_user.email, BackgroundTasks())
    await auth_service.reset_password(db_session, "fixed-raw-token-2", "First1!", BackgroundTasks())

    with pytest.raises(HTTPException) as exc:
        await auth_service.reset_password(db_session, "fixed-raw-token-2", "Second1!", BackgroundTasks())
    assert exc.value.status_code == 400


async def test_reset_password_rejects_expired_token(db_session, admin_user, monkeypatch):
    monkeypatch.setattr(auth_service, "generate_opaque_token", lambda: "fixed-raw-token-3")
    await auth_service.initiate_password_reset(db_session, admin_user.email, BackgroundTasks())

    await db_session.execute(
        update(PasswordResetToken)
        .where(PasswordResetToken.token_hash == hash_opaque_token("fixed-raw-token-3"))
        .values(expires_at=datetime.now(timezone.utc) - timedelta(minutes=1))
    )
    await db_session.commit()

    with pytest.raises(HTTPException) as exc:
        await auth_service.reset_password(db_session, "fixed-raw-token-3", "Whatever1!", BackgroundTasks())
    assert exc.value.status_code == 400


async def test_reset_password_rejects_unknown_token(db_session):
    with pytest.raises(HTTPException) as exc:
        await auth_service.reset_password(db_session, "does-not-exist", "Whatever1!", BackgroundTasks())
    assert exc.value.status_code == 400
