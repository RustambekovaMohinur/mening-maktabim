from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import (
    NotificationPriority,
    NotificationType,
    SecretReportCategory,
    SecretReportStatus,
)


class SecretReportCreateRequest(BaseModel):
    category: SecretReportCategory = SecretReportCategory.OTHER
    subject_title: str = Field(..., min_length=3, max_length=255)
    content: str = Field(..., min_length=10, max_length=4000)


class SecretReportSubmitAck(BaseModel):
    id: int
    masked_sender_ref: str
    category: SecretReportCategory
    status: SecretReportStatus
    created_at: datetime
    message: str = "Maxfiy arizangiz faqat maktab direktoriga xavfsiz tarzda yuborildi."


class SecretReportDirectorResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    school_id: int
    masked_sender_ref: str
    category: SecretReportCategory
    subject_title: str
    content: str
    status: SecretReportStatus
    director_response: str | None
    reviewed_by_id: int | None
    reviewed_at: datetime | None
    created_at: datetime
    updated_at: datetime


class SecretReportUpdateRequest(BaseModel):
    status: SecretReportStatus
    director_response: str | None = Field(default=None, max_length=2000)


class StudentReportRow(BaseModel):
    student_id: int
    student_name: str
    class_name: str | None
    attendance_records: int
    present_count: int
    excused_count: int
    outside_geofence_count: int
    attendance_rate_percent: float
    average_grade: float | None
    star_balance: int
    stars_awarded: int
    stars_penalties: int
    exam_attempts: int
    average_exam_score: float | None
    anticheat_violations: int
    active_spravkas: int


class OneClickReportResponse(BaseModel):
    generated_at: datetime
    school_id: int
    school_name: str
    class_id: int | None
    class_name: str | None
    date_from: date | None
    date_to: date | None
    total_students: int
    overall_attendance_rate_percent: float
    overall_average_grade: float | None
    total_stars_awarded: int
    total_stars_penalties: int
    total_exam_attempts: int
    average_exam_score_percent: float | None
    total_anticheat_incidents: int
    active_spravkas_count: int
    students: list[StudentReportRow]


class NotificationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    school_id: int | None
    recipient_id: int
    sender_id: int | None
    notification_type: NotificationType
    priority: NotificationPriority
    title: str
    message: str
    metadata_json: dict | None
    is_read: bool
    read_at: datetime | None
    created_at: datetime


class NotificationListResponse(BaseModel):
    total: int
    unread_count: int
    items: list[NotificationResponse]
