from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import ExamStatus, SpravaStatus, ViolationType


class NotesToTestRequest(BaseModel):
    subject_id: int
    class_id: int | None = None
    title: str = Field(..., min_length=3, max_length=255)
    note_text: str = Field(..., min_length=30, description="Student lesson note text")
    image_reference_url: str | None = Field(default=None, max_length=500)
    time_limit_minutes: int = Field(default=20, ge=5, le=120)
    max_violations: int = Field(default=2, ge=1, le=5)


class ExamQuestionPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    question_index: int
    question_text: str
    options: list[str]


class ExamQuestionWithAnswer(ExamQuestionPublic):
    correct_option_index: int
    explanation: str | None = None


class ExamResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    school_id: int
    note_submission_id: int | None
    subject_id: int
    class_id: int | None
    created_by_id: int
    student_id: int | None
    title: str
    description: str | None
    max_violations: int
    time_limit_minutes: int
    ai_provider_used: str
    generation_mode: str
    created_at: datetime
    questions: list[ExamQuestionPublic] = Field(default_factory=list)
    active_attempt_id: int | None = None


class ExamSubmitRequest(BaseModel):
    answers: dict[str, int] = Field(
        ...,
        description="Mapping of question_id (as string) -> selected option index (0..3)",
    )


class ExamAttemptResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    exam_id: int
    student_id: int
    status: ExamStatus
    started_at: datetime
    submitted_at: datetime | None
    correct_count: int
    total_questions: int
    score_percent: float
    grade_equivalent: float | None
    violation_count: int
    terminated_reason: str | None
    xp_earned: int = 0


class AntiCheatViolationRequest(BaseModel):
    violation_type: ViolationType
    details: str | None = Field(default=None, max_length=500)


class AntiCheatViolationResponse(BaseModel):
    violation_id: int
    attempt_id: int
    exam_id: int
    violation_type: ViolationType
    violation_count: int
    max_violations: int
    attempt_status: ExamStatus
    exam_terminated: bool
    teacher_notified: bool
    occurred_at: datetime


class OnlineSpravkaCreateRequest(BaseModel):
    student_id: int | None = None
    lesson_id: int | None = None
    subject_id: int | None = None
    absence_date: date
    reason: str = Field(..., min_length=5, max_length=1000)
    document_reference: str = Field(..., min_length=3, max_length=500)
    missed_topic_override: str | None = Field(default=None, max_length=300)


class CatchUpQuestionSchema(BaseModel):
    question_index: int
    question_text: str
    options: list[str]
    correct_option_index: int | None = None
    explanation: str | None = None


class CatchUpQuizResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    spravka_id: int
    student_id: int
    topic: str
    questions: list[CatchUpQuestionSchema]
    is_completed: bool
    score_percent: float | None
    completed_at: datetime | None


class OnlineSpravkaResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    school_id: int
    student_id: int
    submitted_by_id: int
    lesson_id: int | None
    subject_id: int | None
    absence_date: date
    reason: str
    document_reference: str
    status: SpravaStatus
    catchup_summary: str
    ai_provider_used: str
    generation_mode: str
    created_at: datetime
    catchup_quiz: CatchUpQuizResponse | None = None


class CatchUpQuizSubmitRequest(BaseModel):
    answers: list[int] = Field(..., min_length=5, max_length=5)
