import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.departments.models import Department
from app.domains.departments.schemas import DepartmentCreate, DepartmentUpdate


async def create_department(db: AsyncSession, data: DepartmentCreate) -> Department:
    existing = await db.scalar(select(Department).where(Department.name == data.name))
    if existing is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Department name already exists")

    department = Department(name=data.name, description=data.description)
    db.add(department)
    await db.commit()
    await db.refresh(department)
    return department


async def list_departments(db: AsyncSession, is_active: bool | None = None) -> list[Department]:
    query = select(Department).order_by(Department.name)
    if is_active is not None:
        query = query.where(Department.is_active == is_active)
    result = await db.execute(query)
    return list(result.scalars().all())


async def get_department(db: AsyncSession, department_id: uuid.UUID) -> Department:
    department = await db.get(Department, department_id)
    if department is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Department not found")
    return department


async def update_department(db: AsyncSession, department_id: uuid.UUID, data: DepartmentUpdate) -> Department:
    department = await get_department(db, department_id)

    if data.name is not None and data.name != department.name:
        existing = await db.scalar(select(Department).where(Department.name == data.name))
        if existing is not None:
            raise HTTPException(status.HTTP_409_CONFLICT, "Department name already exists")
        department.name = data.name

    if data.description is not None:
        department.description = data.description
    if data.is_active is not None:
        department.is_active = data.is_active

    await db.commit()
    await db.refresh(department)
    return department


async def deactivate_department(db: AsyncSession, department_id: uuid.UUID) -> Department:
    department = await get_department(db, department_id)
    department.is_active = False
    await db.commit()
    await db.refresh(department)
    return department
