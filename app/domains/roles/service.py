import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.roles.models import Role
from app.domains.roles.schemas import RoleCreate, RoleUpdate


async def create_role(db: AsyncSession, data: RoleCreate) -> Role:
    existing = await db.scalar(select(Role).where(Role.name == data.name))
    if existing is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Role name already exists")

    role = Role(name=data.name, description=data.description)
    db.add(role)
    await db.commit()
    await db.refresh(role)
    return role


async def list_roles(db: AsyncSession) -> list[Role]:
    result = await db.execute(select(Role).order_by(Role.name))
    return list(result.scalars().all())


async def get_role(db: AsyncSession, role_id: uuid.UUID) -> Role:
    role = await db.get(Role, role_id)
    if role is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Role not found")
    return role


async def update_role(db: AsyncSession, role_id: uuid.UUID, data: RoleUpdate) -> Role:
    role = await get_role(db, role_id)

    if data.name is not None and data.name != role.name:
        existing = await db.scalar(select(Role).where(Role.name == data.name))
        if existing is not None:
            raise HTTPException(status.HTTP_409_CONFLICT, "Role name already exists")
        role.name = data.name

    if data.description is not None:
        role.description = data.description

    await db.commit()
    await db.refresh(role)
    return role


async def delete_role(db: AsyncSession, role_id: uuid.UUID) -> None:
    role = await get_role(db, role_id)
    await db.delete(role)
    await db.commit()
