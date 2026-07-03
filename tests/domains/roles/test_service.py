import uuid

import pytest
from fastapi import HTTPException

from app.domains.roles import service
from app.domains.roles.schemas import RoleCreate, RoleUpdate


async def test_create_and_get_role(db_session):
    role = await service.create_role(db_session, RoleCreate(name="manager"))
    fetched = await service.get_role(db_session, role.id)
    assert fetched.name == "manager"


async def test_create_role_duplicate_conflicts(db_session):
    await service.create_role(db_session, RoleCreate(name="lead"))

    with pytest.raises(HTTPException) as exc:
        await service.create_role(db_session, RoleCreate(name="lead"))
    assert exc.value.status_code == 409


async def test_get_missing_role_404(db_session):
    with pytest.raises(HTTPException) as exc:
        await service.get_role(db_session, uuid.uuid4())
    assert exc.value.status_code == 404


async def test_update_role_rejects_duplicate_name(db_session):
    await service.create_role(db_session, RoleCreate(name="viewer"))
    editor = await service.create_role(db_session, RoleCreate(name="editor"))

    with pytest.raises(HTTPException) as exc:
        await service.update_role(db_session, editor.id, RoleUpdate(name="viewer"))
    assert exc.value.status_code == 409


async def test_delete_role(db_session):
    role = await service.create_role(db_session, RoleCreate(name="temp"))
    await service.delete_role(db_session, role.id)

    with pytest.raises(HTTPException):
        await service.get_role(db_session, role.id)
