import uuid

from fastapi import APIRouter, BackgroundTasks, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db
from app.core.deps import require_roles
from app.domains.users import service
from app.domains.users.models import User
from app.domains.users.schemas import RoleAssignRequest, UserCreate, UserOut, UserUpdate

router = APIRouter(
    prefix="/admin/users",
    tags=["admin:users"],
    dependencies=[Depends(require_roles("admin"))],
)


@router.post("", response_model=UserOut, status_code=201)
async def create_user(
    data: UserCreate,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):
    return await service.create_user(db, data, created_by=current_user, background_tasks=background_tasks)


@router.get("", response_model=list[UserOut])
async def list_users(
    department_id: uuid.UUID | None = None,
    role_id: uuid.UUID | None = None,
    is_active: bool | None = None,
    skip: int = 0,
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
):
    return await service.list_users(
        db, department_id=department_id, role_id=role_id, is_active=is_active, skip=skip, limit=limit
    )


@router.get("/{user_id}", response_model=UserOut)
async def get_user(user_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    return await service.get_user(db, user_id)


@router.patch("/{user_id}", response_model=UserOut)
async def update_user(user_id: uuid.UUID, data: UserUpdate, db: AsyncSession = Depends(get_db)):
    return await service.update_user(db, user_id, data)


@router.delete("/{user_id}", status_code=204)
async def delete_user(user_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    await service.deactivate_user(db, user_id)


@router.post("/{user_id}/roles", response_model=UserOut)
async def assign_roles(
    user_id: uuid.UUID,
    data: RoleAssignRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):
    return await service.assign_roles(db, user_id, data.role_ids, assigned_by=current_user)


@router.delete("/{user_id}/roles/{role_id}", response_model=UserOut)
async def revoke_role(user_id: uuid.UUID, role_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    return await service.revoke_role(db, user_id, role_id)


@router.post("/{user_id}/reset-password", status_code=202)
async def admin_reset_password(
    user_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    from app.domains.auth.service import initiate_password_reset

    user = await service.get_user(db, user_id)
    await initiate_password_reset(db, user.email, background_tasks)
    return {"detail": "Password reset email sent"}
