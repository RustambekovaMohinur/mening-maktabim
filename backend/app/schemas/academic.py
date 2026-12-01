from __future__ import annotations

from datetime import date, datetime, time

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.enums import GradeType, HomeworkSubmissionStatus, LeaveStatus


class TimetableSlotCreate(BaseModel):
    class_id: int
    subject_id: int
    teacher_id: int
    day_of_week: int = Field(..., ge=1, le=6, description="1=Dushanba .. 6=Shanba")
    period_number: int = Field(..., ge=1, le=8)
    start_time: time
    end_time: time
    room: str = Field(..., min_length=1, max_length=40)

    @model_validator(mode="after")
    def validate_times(self) -> "TimetableSlotCreate":
        if self.end_time <= self.start_time:
            raise ValueError("end_time must be after start_time")
        return self


class TimetableSlotUpdate(BaseModel):
    subject_id: int | None = None
    teacher_id: int | None = None
    day_of_week: int | None = Field(default=None, ge=1, le=6)
    period_number: int | None = Field(default=None, ge=1, le=8)
    start_time: time | None = None
    end_time: time | None = None
    room: str | None = Field(default=None, min_length=1, max_length=40)
    is_active: bool | None = None


class TimetableSlotResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    school_id: int
    class_id: int
    subject_id: int
    teacher_id: int
    day_of_week: int
    period_number: int
    start_time: time
    end_time: time
    room: str
    is_active: bool
    subject_name: str | None = None
    teacher_name: str | None = None
    class_name: str | None = None


class LessonCreate(BaseModel):
    class_id: int
    subject_id: int
    teacher_id: int | None = None
    timetable_slot_id: int | None = None
    lesson_date: date
    topic: str = Field(..., min_length=2, max_length=300)
    description: str | None = None
    materials_url: str | None = Field(default=None, max_length=500)


class LessonUpdate(BaseModel):
    topic: str | None = Field(default=None, min_length=2, max_length=300)
    description: str | None = None
    materials_url: str | None = Field(default=None, max_length=500)


class LessonResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    school_id: int
    class_id: int
    subject_id: int
    teacher_id: int
    timetable_slot_id: int | None
    lesson_date: date
    topic: str
    description: str | None
    materials_url: str | None
    created_at: datetime


class HomeworkCreate(BaseModel):
    lesson_id: int | None = None
    class_id: int
    subject_id: int
    title: str = Field(..., min_length=2, max_length=255)
    description: str = Field(..., min_length=3)
    due_date: datetime
    max_score: int = Field(default=5, ge=1, le=100)


class HomeworkResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    school_id: int
    lesson_id: int | None
    class_id: int
    subject_id: int
    teacher_id: int
    title: str
    description: str
    due_date: datetime
    max_score: int
    created_at: datetime


class HomeworkSubmissionCreate(BaseModel):
    content_text: str = Field(..., min_length=2)
    attachment_url: str | None = Field(default=None, max_length=500)


class HomeworkSubmissionGradeRequest(BaseModel):
    teacher_score: float = Field(..., ge=1.0, le=100.0)
    teacher_feedback: str | None = None


class HomeworkSubmissionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    homework_id: int
    student_id: int
    content_text: str
    attachment_url: str | None
    status: HomeworkSubmissionStatus
    teacher_score: float | None
    teacher_feedback: str | None
    submitted_at: datetime
    graded_at: datetime | None


class GradeCreate(BaseModel):
    student_id: int
    class_id: int
    subject_id: int
    lesson_id: int | None = None
    grade_type: GradeType = GradeType.LESSON
    score: float = Field(..., ge=1.0, le=5.0)
    quarter: int | None = Field(default=None, ge=1, le=4)
    comment: str | None = None
    is_mystery: bool = False


class GradeUpdate(BaseModel):
    score: float | None = Field(default=None, ge=1.0, le=5.0)
    comment: str | None = None
    quarter: int | None = Field(default=None, ge=1, le=4)


class GradeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    school_id: int
    student_id: int
    class_id: int
    subject_id: int
    teacher_id: int
    lesson_id: int | None
    grade_type: GradeType
    score: float | None
    quarter: int | None
    comment: str | None
    is_mystery: bool
    is_revealed: bool
    revealed_at: datetime | None
    boosted_by_stars: bool
    original_score: float | None
    graded_at: datetime


class TeacherLeaveCreate(BaseModel):
    leave_date: date
    period_numbers: list[int] = Field(..., min_length=1)
    reason: str = Field(..., min_length=5)
    substitute_teacher_id: int | None = None

    @model_validator(mode="after")
    def validate_periods(self) -> "TeacherLeaveCreate":
        for p in self.period_numbers:
            if p < 1 or p > 8:
                raise ValueError("period_numbers must contain values between 1 and 8")
        return self


class TeacherLeaveReview(BaseModel):
    status: LeaveStatus
    substitute_teacher_id: int | None = None
    review_note: str | None = None

    @model_validator(mode="after")
    def validate_decision(self) -> "TeacherLeaveReview":
        if self.status not in {LeaveStatus.APPROVED, LeaveStatus.REJECTED}:
            raise ValueError("Review status must be 'approved' or 'rejected'")
        return self


class TeacherLeaveResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    school_id: int
    teacher_id: int
    leave_date: date
    period_numbers: list[int]
    reason: str
    substitute_teacher_id: int | None
    status: LeaveStatus
    reviewed_by_id: int | None
    review_note: str | None
    reviewed_at: datetime | None
    created_at: datetime
    notified_users_count: int = 0
