"""Authentication, user, role and permission schemas."""

from __future__ import annotations

import re
from typing import Annotated

from pydantic import AfterValidator, BaseModel, Field

from app.core.security import password_policy_errors
from app.schemas.common import ORMModel, UtcDatetime

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z0-9-]{2,}$")


def _check_policy(value: str) -> str:
    errors = password_policy_errors(value)
    if errors:
        raise ValueError("; ".join(errors))
    return value


def _check_email(value: str) -> str:
    cleaned = value.strip().lower()
    if not _EMAIL_RE.match(cleaned):
        raise ValueError("Dirección de correo electrónico inválida")
    return cleaned


StrongPassword = Annotated[str, Field(max_length=256), AfterValidator(_check_policy)]
EmailAddress = Annotated[str, Field(min_length=3, max_length=255), AfterValidator(_check_email)]


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=255)
    password: str = Field(min_length=1, max_length=256)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=10)


class LogoutRequest(BaseModel):
    refresh_token: str | None = None


class UserMe(BaseModel):
    id: int
    username: str
    email: str
    full_name: str
    is_active: bool
    roles: list[str]
    permissions: list[str]
    last_login_at: UtcDatetime | None
    created_at: UtcDatetime


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserMe


class UpdateMeRequest(BaseModel):
    full_name: str = Field(min_length=1, max_length=255)
    email: EmailAddress


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=256)
    new_password: StrongPassword


class PasswordResetRequest(BaseModel):
    email: EmailAddress


class PasswordResetConfirm(BaseModel):
    token: str = Field(min_length=10, max_length=256)
    new_password: StrongPassword


class UserSessionOut(BaseModel):
    id: int
    ip_address: str | None
    user_agent: str | None
    created_at: UtcDatetime
    last_seen_at: UtcDatetime | None
    expires_at: UtcDatetime
    current: bool


class AdminSessionOut(UserSessionOut):
    user_id: int
    username: str
    full_name: str


class PermissionOut(ORMModel):
    id: int
    code: str
    module: str
    description: str


class RoleRef(ORMModel):
    id: int
    name: str
    display_name: str


class RoleOut(ORMModel):
    id: int
    name: str
    display_name: str
    description: str
    is_system: bool
    permissions: list[PermissionOut]
    user_count: int


class RoleCreate(BaseModel):
    name: str = Field(min_length=2, max_length=64, pattern=r"^[a-z][a-z0-9_]*$")
    display_name: str = Field(min_length=2, max_length=128)
    description: str = Field("", max_length=2000)
    permission_ids: list[int] = Field(default_factory=list)


class RoleUpdate(BaseModel):
    display_name: str = Field(min_length=2, max_length=128)
    description: str = Field("", max_length=2000)


class RolePermissionsUpdate(BaseModel):
    permission_ids: list[int]


class UserOut(ORMModel):
    id: int
    username: str
    email: str
    full_name: str
    is_active: bool
    roles: list[RoleRef]
    last_login_at: UtcDatetime | None
    created_at: UtcDatetime
    updated_at: UtcDatetime


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=64, pattern=r"^[A-Za-z0-9._-]+$")
    email: EmailAddress
    full_name: str = Field(min_length=1, max_length=255)
    password: StrongPassword
    role_ids: list[int] = Field(default_factory=list)
    is_active: bool = True


class UserUpdate(BaseModel):
    email: EmailAddress
    full_name: str = Field(min_length=1, max_length=255)


class UserStatusUpdate(BaseModel):
    is_active: bool


class UserRolesUpdate(BaseModel):
    role_ids: list[int]


class AdminResetPassword(BaseModel):
    new_password: StrongPassword


class UserOption(ORMModel):
    id: int
    username: str
    full_name: str
