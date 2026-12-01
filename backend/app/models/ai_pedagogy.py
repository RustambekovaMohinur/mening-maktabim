from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Enum as SAEnum,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, utc_now
from app.models.enums import ExamStatus, SpravaStatus, ViolationType


class NoteSubmission(TimestampMixin, Base):
    __tablename__ = "note_submissions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(
        ForeignKey("schools.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    student_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    subject_id: Mapped[int] = mapped_column(
        ForeignKey("subjects.id", ondelete="CASCADE"),
        nullable=False,
    )
    class_id: Mapped[int | None] = mapped_column(
        ForeignKey("class_groups.id", ondelete="SET NULL"),
        nullable=True,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    note_text: Mapped[str] = mapped_column(Text, nullable=False)
    image_reference_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    ai_provider_used: Mapped[str] = mapped_column(String(50), nullable=False)
    generation_mode: Mapped[str] = mapped_column(String(50), nullable=False)  # live_llm | deterministic_fallback


class Exam(TimestampMixin, Base):
    __tablename__ = "exams"
    __table_args__ = (
        Index("ix_exams_school_subject", "school_id", "subject_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(
        ForeignKey("schools.id", ondelete="CASCADE"),
        nullable=False,
    )
    note_submission_id: Mapped[int | None] = mapped_column(
        ForeignKey("note_submissions.id", ondelete="SET NULL"),
        nullable=True,
    )
    subject_id: Mapped[int] = mapped_column(
        ForeignKey("subjects.id", ondelete="CASCADE"),
        nullable=False,
    )
    class_id: Mapped[int | None] = mapped_column(
        ForeignKey("class_groups.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_by_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    student_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    max_violations: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    time_limit_minutes: Mapped[int] = mapped_column(Integer, default=20, nullable=False)
    ai_provider_used: Mapped[str] = mapped_column(String(50), nullable=False, default="manual")
    generation_mode: Mapped[str] = mapped_column(String(50), nullable=False, default="manual")


class ExamQuestion(Base):
    __tablename__ = "exam_questions"
    __table_args__ = (
        Index("ix_exam_questions_exam_idx", "exam_id", "question_index"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    exam_id: Mapped[int] = mapped_column(
        ForeignKey("exams.id", ondelete="CASCADE"),
        nullable=False,
    )
    question_index: Mapped[int] = mapped_column(Integer, nullable=False)  # 1..10
    question_text: Mapped[str] = mapped_column(Text, nullable=False)
    options: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    correct_option_index: Mapped[int] = mapped_column(Integer, nullable=False)  # 0..3
    explanation: Mapped[str | None] = mapped_column(Text, nullable=True)


class ExamAttempt(TimestampMixin, Base):
    __tablename__ = "exam_attempts"
    __table_args__ = (
        Index("ix_exam_attempts_exam_student", "exam_id", "student_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    exam_id: Mapped[int] = mapped_column(
        ForeignKey("exams.id", ondelete="CASCADE"),
        nullable=False,
    )
    student_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    status: Mapped[ExamStatus] = mapped_column(
        SAEnum(ExamStatus, name="exam_status_enum", native_enum=False),
        default=ExamStatus.IN_PROGRESS,
        nullable=False,
        index=True,
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        server_default=func.now(),
        nullable=False,
    )
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    answers: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # {str(question_id): selected_index}
    correct_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_questions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    score_percent: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    grade_equivalent: Mapped[float | None] = mapped_column(Float, nullable=True)
    violation_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    terminated_reason: Mapped[str | None] = mapped_column(Text, nullable=True)


class AntiCheatViolation(Base):
    __tablename__ = "anticheat_violations"
    __table_args__ = (
        Index("ix_anticheat_exam_student", "exam_id", "student_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    attempt_id: Mapped[int] = mapped_column(
        ForeignKey("exam_attempts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    exam_id: Mapped[int] = mapped_column(
        ForeignKey("exams.id", ondelete="CASCADE"),
        nullable=False,
    )
    student_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    violation_type: Mapped[ViolationType] = mapped_column(
        SAEnum(ViolationType, name="violation_type_enum", native_enum=False),
        nullable=False,
    )
    details: Mapped[str | None] = mapped_column(Text, nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        server_default=func.now(),
        nullable=False,
    )


class AbsenceSprava(TimestampMixin, Base):
    """Online Spravka + AI Tutor catch-up workflow."""

    __tablename__ = "absence_spravkas"
    __table_args__ = (
        Index("ix_spravka_student_date", "student_id", "absence_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    school_id: Mapped[int] = mapped_column(
        ForeignKey("schools.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    student_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    submitted_by_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    lesson_id: Mapped[int | None] = mapped_column(
        ForeignKey("lessons.id", ondelete="SET NULL"),
        nullable=True,
    )
    subject_id: Mapped[int | None] = mapped_column(
        ForeignKey("subjects.id", ondelete="SET NULL"),
        nullable=True,
    )
    absence_date: Mapped[date] = mapped_column(Date, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    document_reference: Mapped[str] = mapped_column(String(500), nullable=False)
    status: Mapped[SpravaStatus] = mapped_column(
        SAEnum(SpravaStatus, name="sprava_status_enum", native_enum=False),
        default=SpravaStatus.APPROVED,
        nullable=False,
        index=True,
    )
    reviewed_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    catchup_summary: Mapped[str] = mapped_column(Text, nullable=False)
    ai_provider_used: Mapped[str] = mapped_column(String(50), nullable=False)
    generation_mode: Mapped[str] = mapped_column(String(50), nullable=False)


class CatchUpQuiz(TimestampMixin, Base):
    __tablename__ = "catchup_quizzes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    spravka_id: Mapped[int] = mapped_column(
        ForeignKey("absence_spravkas.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    student_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    topic: Mapped[str] = mapped_column(String(300), nullable=False)
    questions: Mapped[list[dict]] = mapped_column(JSON, nullable=False)  # 5 structured comprehension MCQs
    is_completed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    student_answers: Mapped[list[int] | None] = mapped_column(JSON, nullable=True)
    score_percent: Mapped[float | None] = mapped_column(Float, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
