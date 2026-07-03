import uuid

import pytest
from fastapi import HTTPException

from app.domains.departments import service
from app.domains.departments.schemas import DepartmentCreate, DepartmentUpdate


async def test_create_and_get_department(db_session):
    dept = await service.create_department(db_session, DepartmentCreate(name="Engineering"))
    fetched = await service.get_department(db_session, dept.id)
    assert fetched.name == "Engineering"


async def test_create_department_duplicate_name_conflicts(db_session):
    await service.create_department(db_session, DepartmentCreate(name="Sales"))

    with pytest.raises(HTTPException) as exc:
        await service.create_department(db_session, DepartmentCreate(name="Sales"))
    assert exc.value.status_code == 409


async def test_get_missing_department_404(db_session):
    with pytest.raises(HTTPException) as exc:
        await service.get_department(db_session, uuid.uuid4())
    assert exc.value.status_code == 404


async def test_update_department_rejects_duplicate_name(db_session):
    await service.create_department(db_session, DepartmentCreate(name="HR"))
    finance = await service.create_department(db_session, DepartmentCreate(name="Finance"))

    with pytest.raises(HTTPException) as exc:
        await service.update_department(db_session, finance.id, DepartmentUpdate(name="HR"))
    assert exc.value.status_code == 409


async def test_deactivate_department(db_session):
    dept = await service.create_department(db_session, DepartmentCreate(name="Marketing"))
    deactivated = await service.deactivate_department(db_session, dept.id)
    assert deactivated.is_active is False
