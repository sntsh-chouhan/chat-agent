import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr

from app.domains.departments.schemas import DepartmentOut
from app.domains.roles.schemas import RoleOut


class UserCreate(BaseModel):
    email: EmailStr
    full_name: str
    department_id: uuid.UUID
    role_ids: list[uuid.UUID] = []


class UserUpdate(BaseModel):
    full_name: str | None = None
    department_id: uuid.UUID | None = None
    is_active: bool | None = None


class RoleAssignRequest(BaseModel):
    role_ids: list[uuid.UUID]


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    full_name: str
    department: DepartmentOut
    roles: list[RoleOut]
    is_active: bool
    must_change_password: bool
    last_login_at: datetime | None
    created_at: datetime
