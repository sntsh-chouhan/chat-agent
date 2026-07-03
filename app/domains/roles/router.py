import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db
from app.core.deps import require_roles
from app.domains.roles import service
from app.domains.roles.schemas import RoleCreate, RoleOut, RoleUpdate

router = APIRouter(
    prefix="/admin/roles",
    tags=["admin:roles"],
    dependencies=[Depends(require_roles("admin"))],
)


@router.post("", response_model=RoleOut, status_code=201)
async def create_role(data: RoleCreate, db: AsyncSession = Depends(get_db)):
    return await service.create_role(db, data)


@router.get("", response_model=list[RoleOut])
async def list_roles(db: AsyncSession = Depends(get_db)):
    return await service.list_roles(db)


@router.get("/{role_id}", response_model=RoleOut)
async def get_role(role_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    return await service.get_role(db, role_id)


@router.patch("/{role_id}", response_model=RoleOut)
async def update_role(role_id: uuid.UUID, data: RoleUpdate, db: AsyncSession = Depends(get_db)):
    return await service.update_role(db, role_id, data)


@router.delete("/{role_id}", status_code=204)
async def delete_role(role_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    await service.delete_role(db, role_id)
