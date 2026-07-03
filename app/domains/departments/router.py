import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db
from app.core.deps import require_roles
from app.domains.departments import service
from app.domains.departments.schemas import DepartmentCreate, DepartmentOut, DepartmentUpdate

router = APIRouter(
    prefix="/admin/departments",
    tags=["admin:departments"],
    dependencies=[Depends(require_roles("admin"))],
)


@router.post("", response_model=DepartmentOut, status_code=201)
async def create_department(data: DepartmentCreate, db: AsyncSession = Depends(get_db)):
    return await service.create_department(db, data)


@router.get("", response_model=list[DepartmentOut])
async def list_departments(is_active: bool | None = None, db: AsyncSession = Depends(get_db)):
    return await service.list_departments(db, is_active=is_active)


@router.get("/{department_id}", response_model=DepartmentOut)
async def get_department(department_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    return await service.get_department(db, department_id)


@router.patch("/{department_id}", response_model=DepartmentOut)
async def update_department(department_id: uuid.UUID, data: DepartmentUpdate, db: AsyncSession = Depends(get_db)):
    return await service.update_department(db, department_id, data)


@router.delete("/{department_id}", status_code=204)
async def delete_department(department_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    await service.deactivate_department(db, department_id)
