from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.enums import UserRole


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    full_name: str = Field(..., min_length=2, max_length=255)
    role: UserRole
    school_id: int | None = None
    phone: str | None = Field(default=None, max_length=32)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)


class RefreshTokenRequest(BaseModel):
    refresh_token: str = Field(..., min_length=10)


class LogoutRequest(BaseModel):
    refresh_token: str | None = None


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    school_id: int | None
    email: EmailStr
    phone: str | None
    full_name: str
    role: UserRole
    is_active: bool
    avatar_url: str | None
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in_minutes: int
    user: UserResponse


class MeResponse(UserResponse):
    school_name: str | None = None
    enrolled_class_ids: list[int] = Field(default_factory=list)
    linked_student_ids: list[int] = Field(default_factory=list)


class PublicSchoolOption(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    code: str


class BootstrapStatusResponse(BaseModel):
    needs_bootstrap: bool
    schools: list[PublicSchoolOption] = Field(default_factory=list)


class BootstrapSchoolRequest(BaseModel):
    school_name: str = Field(..., min_length=3, max_length=255)
    school_code: str = Field(..., min_length=2, max_length=64)
    region: str = Field(default="Toshkent shahri", max_length=120)
    district: str = Field(default="Markaziy tuman", max_length=120)
    address: str = Field(..., min_length=5, max_length=500)
    school_phone: str | None = Field(default=None, max_length=32)
    latitude: float = Field(default=41.311081, ge=-90.0, le=90.0)
    longitude: float = Field(default=69.240562, ge=-180.0, le=180.0)
    geofence_radius_meters: float = Field(default=150.0, ge=20.0, le=2000.0)
    director_full_name: str = Field(..., min_length=2, max_length=255)
    director_email: EmailStr
    director_password: str = Field(..., min_length=8, max_length=128)
    director_phone: str | None = Field(default=None, max_length=32)
