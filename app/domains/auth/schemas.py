import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr

from app.domains.departments.schemas import DepartmentOut
from app.domains.roles.schemas import RoleOut


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RefreshRequest(BaseModel):
    refresh_token: str


class LogoutRequest(BaseModel):
    refresh_token: str


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str


class MeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    full_name: str
    department: DepartmentOut
    roles: list[RoleOut]
    must_change_password: bool
    last_login_at: datetime | None
