import uuid

from fastapi import BackgroundTasks, HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.core.security import hash_password
from app.domains.departments.service import get_department
from app.domains.roles.models import Role
from app.domains.users.models import User, user_roles
from app.domains.users.schemas import UserCreate, UserUpdate
from app.shared.email import send_welcome_email


def _user_query():
    return (
        select(User)
        .options(selectinload(User.roles), selectinload(User.department))
        .execution_options(populate_existing=True)
    )


async def _get_roles_by_ids(db: AsyncSession, role_ids: list[uuid.UUID]) -> list[Role]:
    if not role_ids:
        return []
    result = await db.execute(select(Role).where(Role.id.in_(role_ids)))
    roles = list(result.scalars().all())
    if len(roles) != len(set(role_ids)):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "One or more role_ids do not exist")
    return roles


async def create_user(
    db: AsyncSession,
    data: UserCreate,
    created_by: User,
    background_tasks: BackgroundTasks,
) -> User:
    existing = await db.scalar(select(User).where(User.email == data.email))
    if existing is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Email already registered")

    await get_department(db, data.department_id)
    roles = await _get_roles_by_ids(db, data.role_ids)

    user = User(
        email=data.email,
        full_name=data.full_name,
        hashed_password=hash_password(settings.DEFAULT_PASSWORD),
        department_id=data.department_id,
        created_by=created_by.id,
        must_change_password=True,
        roles=roles,
    )
    db.add(user)
    await db.commit()

    background_tasks.add_task(send_welcome_email, user.email, user.full_name, settings.DEFAULT_PASSWORD)

    return await get_user(db, user.id)


async def list_users(
    db: AsyncSession,
    department_id: uuid.UUID | None = None,
    role_id: uuid.UUID | None = None,
    is_active: bool | None = None,
    skip: int = 0,
    limit: int = 50,
) -> list[User]:
    query = _user_query().offset(skip).limit(limit).order_by(User.created_at.desc())

    if department_id is not None:
        query = query.where(User.department_id == department_id)
    if is_active is not None:
        query = query.where(User.is_active == is_active)
    if role_id is not None:
        query = query.where(User.roles.any(Role.id == role_id))

    result = await db.execute(query)
    return list(result.scalars().unique().all())


async def get_user(db: AsyncSession, user_id: uuid.UUID) -> User:
    result = await db.execute(_user_query().where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    return user


async def update_user(db: AsyncSession, user_id: uuid.UUID, data: UserUpdate) -> User:
    user = await get_user(db, user_id)

    if data.department_id is not None:
        await get_department(db, data.department_id)
        user.department_id = data.department_id
    if data.full_name is not None:
        user.full_name = data.full_name
    if data.is_active is not None:
        user.is_active = data.is_active

    await db.commit()
    return await get_user(db, user_id)


async def deactivate_user(db: AsyncSession, user_id: uuid.UUID) -> None:
    user = await get_user(db, user_id)
    user.is_active = False
    await db.commit()

    from app.domains.auth.service import revoke_all_refresh_tokens_for_user

    await revoke_all_refresh_tokens_for_user(db, user.id)


async def assign_roles(db: AsyncSession, user_id: uuid.UUID, role_ids: list[uuid.UUID], assigned_by: User) -> User:
    await get_user(db, user_id)
    await _get_roles_by_ids(db, role_ids)

    for role_id in role_ids:
        stmt = (
            pg_insert(user_roles)
            .values(user_id=user_id, role_id=role_id, assigned_by=assigned_by.id)
            .on_conflict_do_nothing(index_elements=["user_id", "role_id"])
        )
        await db.execute(stmt)

    await db.commit()
    return await get_user(db, user_id)


async def revoke_role(db: AsyncSession, user_id: uuid.UUID, role_id: uuid.UUID) -> User:
    await get_user(db, user_id)
    await db.execute(delete(user_roles).where(user_roles.c.user_id == user_id, user_roles.c.role_id == role_id))
    await db.commit()
    return await get_user(db, user_id)
