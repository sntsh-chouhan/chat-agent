import uuid

import pytest
from fastapi import BackgroundTasks, HTTPException

from app.core.security import hash_password
from app.domains.auth import service as auth_service
from app.domains.roles.models import Role
from app.domains.users import service as users_service
from app.domains.users.schemas import UserCreate, UserUpdate


async def test_create_user_success(db_session, department, admin_role, admin_user):
    data = UserCreate(
        email="new@example.com", full_name="New Person", department_id=department.id, role_ids=[admin_role.id]
    )
    user = await users_service.create_user(db_session, data, created_by=admin_user, background_tasks=BackgroundTasks())

    assert user.email == "new@example.com"
    assert user.must_change_password is True
    assert {r.id for r in user.roles} == {admin_role.id}


async def test_create_user_duplicate_email_conflicts(db_session, department, admin_user):
    data = UserCreate(email=admin_user.email, full_name="Dup", department_id=department.id, role_ids=[])

    with pytest.raises(HTTPException) as exc:
        await users_service.create_user(db_session, data, created_by=admin_user, background_tasks=BackgroundTasks())
    assert exc.value.status_code == 409


async def test_create_user_unknown_department_raises_404(db_session, admin_user):
    data = UserCreate(email="x@example.com", full_name="X", department_id=uuid.uuid4(), role_ids=[])

    with pytest.raises(HTTPException) as exc:
        await users_service.create_user(db_session, data, created_by=admin_user, background_tasks=BackgroundTasks())
    assert exc.value.status_code == 404


async def test_create_user_unknown_role_raises_400(db_session, department, admin_user):
    data = UserCreate(email="y@example.com", full_name="Y", department_id=department.id, role_ids=[uuid.uuid4()])

    with pytest.raises(HTTPException) as exc:
        await users_service.create_user(db_session, data, created_by=admin_user, background_tasks=BackgroundTasks())
    assert exc.value.status_code == 400


async def test_assign_and_revoke_role(db_session, department, admin_user):
    employee_role = Role(name="employee")
    db_session.add(employee_role)
    await db_session.commit()
    await db_session.refresh(employee_role)

    data = UserCreate(email="z@example.com", full_name="Z", department_id=department.id, role_ids=[])
    user = await users_service.create_user(db_session, data, created_by=admin_user, background_tasks=BackgroundTasks())

    updated = await users_service.assign_roles(db_session, user.id, [employee_role.id], assigned_by=admin_user)
    assert {r.id for r in updated.roles} == {employee_role.id}

    revoked = await users_service.revoke_role(db_session, user.id, employee_role.id)
    assert revoked.roles == []


async def test_deactivate_user_revokes_refresh_tokens(db_session, department, admin_user):
    data = UserCreate(email="w@example.com", full_name="W", department_id=department.id, role_ids=[])
    user = await users_service.create_user(db_session, data, created_by=admin_user, background_tasks=BackgroundTasks())
    user.must_change_password = False
    user.hashed_password = hash_password("Whatever1!")
    await db_session.commit()

    pair = await auth_service.login(db_session, user.email, "Whatever1!")

    await users_service.deactivate_user(db_session, user.id)

    with pytest.raises(HTTPException):
        await auth_service.refresh_access_token(db_session, pair.refresh_token)


async def test_update_user_partial_fields(db_session, department, admin_user):
    data = UserCreate(email="u@example.com", full_name="U", department_id=department.id, role_ids=[])
    user = await users_service.create_user(db_session, data, created_by=admin_user, background_tasks=BackgroundTasks())

    updated = await users_service.update_user(db_session, user.id, UserUpdate(full_name="Updated Name"))
    assert updated.full_name == "Updated Name"


async def test_get_missing_user_404(db_session):
    with pytest.raises(HTTPException) as exc:
        await users_service.get_user(db_session, uuid.uuid4())
    assert exc.value.status_code == 404
