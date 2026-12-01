from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class SchoolCreate(BaseModel):
    name: str = Field(..., min_length=3, max_length=255)
    code: str = Field(..., min_length=2, max_length=64)
    region: str = Field(default="Toshkent shahri", max_length=120)
    district: str = Field(default="Yunusobod tumani", max_length=120)
    address: str = Field(..., min_length=5, max_length=500)
    phone: str | None = Field(default=None, max_length=32)
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    geofence_radius_meters: float = Field(default=150.0, ge=20.0, le=2000.0)


class SchoolUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=3, max_length=255)
    address: str | None = Field(default=None, min_length=5, max_length=500)
    phone: str | None = Field(default=None, max_length=32)
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)
    geofence_radius_meters: float | None = Field(default=None, ge=20.0, le=2000.0)


class SchoolResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    code: str
    region: str
    district: str
    address: str
    phone: str | None
    latitude: float
    longitude: float
    geofence_radius_meters: float
    is_active: bool
    created_at: datetime


class ParentStudentLinkCreate(BaseModel):
    parent_id: int
    student_id: int
    relationship_type: str = Field(default="parent", min_length=2, max_length=50)


class ParentStudentLinkResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    parent_id: int
    student_id: int
    relationship_type: str
    created_at: datetime


class ClassGroupCreate(BaseModel):
    school_id: int | None = None
    name: str = Field(..., min_length=2, max_length=50)
    grade_level: int = Field(..., ge=1, le=11)
    academic_year: str = Field(default="2025-2026", max_length=20)
    homeroom_teacher_id: int | None = None


class ClassGroupUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=50)
    grade_level: int | None = Field(default=None, ge=1, le=11)
    homeroom_teacher_id: int | None = None


class ClassGroupResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    school_id: int
    name: str
    grade_level: int
    academic_year: str
    homeroom_teacher_id: int | None
    created_at: datetime


class ClassEnrollmentCreate(BaseModel):
    student_id: int


class ClassEnrollmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    class_id: int
    student_id: int
    is_active: bool
    enrolled_at: datetime


class SubjectCreate(BaseModel):
    school_id: int | None = None
    name: str = Field(..., min_length=2, max_length=120)
    code: str = Field(..., min_length=2, max_length=32)
    description: str | None = Field(default=None, max_length=500)


class SubjectResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    school_id: int
    name: str
    code: str
    description: str | None
    created_at: datetime


class SubjectAssignmentCreate(BaseModel):
    class_id: int
    subject_id: int
    teacher_id: int
    academic_year: str = Field(default="2025-2026", max_length=20)


class SubjectAssignmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    class_id: int
    subject_id: int
    teacher_id: int
    academic_year: str
    created_at: datetime
