from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.limiter import limiter
from app.core.security import (
    ensure_same_school,
    ensure_student_access,
    get_current_user,
    require_roles,
)
from app.db.session import get_db
from app.models.academic import Lesson
from app.models.ai_pedagogy import (
    AbsenceSprava,
    AntiCheatViolation,
    CatchUpQuiz,
    Exam,
    ExamAttempt,
    ExamQuestion,
    NoteSubmission,
)
from app.models.enums import (
    AttendanceStatus,
    ExamStatus,
    NotificationPriority,
    NotificationType,
    SpravaStatus,
    UserRole,
)
from app.models.safety import AttendanceLog
from app.models.user_school import Subject, SubjectAssignment, User
from app.schemas.ai_pedagogy import (
    AntiCheatViolationRequest,
    AntiCheatViolationResponse,
    CatchUpQuestionSchema,
    CatchUpQuizResponse,
    CatchUpQuizSubmitRequest,
    ExamAttemptResponse,
    ExamQuestionPublic,
    ExamResponse,
    ExamSubmitRequest,
    NotesToTestRequest,
    OnlineSpravkaCreateRequest,
    OnlineSpravkaResponse,
)
from app.services.ai_service import ai_service
from app.services.gamification_service import record_student_activity
from app.services.notification_service import (
    bulk_create_notifications,
    get_linked_parent_ids,
    get_student_active_class_id,
    get_student_homeroom_teacher_id,
)

router = APIRouter(tags=["AI Pedagogy, Anti-Cheat & Online Spravka"])


def _score_percent_to_grade(score_percent: float) -> float:
    if score_percent >= 86.0:
        return 5.0
    if score_percent >= 71.0:
        return 4.0
    if score_percent >= 56.0:
        return 3.0
    return 2.0


def _serialize_catchup_quiz(quiz: CatchUpQuiz, reveal_answers: bool) -> CatchUpQuizResponse:
    qs: list[CatchUpQuestionSchema] = []
    for idx, q in enumerate(quiz.questions, start=1):
        qs.append(
            CatchUpQuestionSchema(
                question_index=q.get("question_index", idx),
                question_text=q["question_text"],
                options=q["options"],
                correct_option_index=q["correct_option_index"] if reveal_answers else None,
                explanation=q.get("explanation") if reveal_answers else None,
            )
        )
    return CatchUpQuizResponse(
        id=quiz.id,
        spravka_id=quiz.spravka_id,
        student_id=quiz.student_id,
        topic=quiz.topic,
        questions=qs,
        is_completed=quiz.is_completed,
        score_percent=quiz.score_percent,
        completed_at=quiz.completed_at,
    )


@router.post(
    "/ai/notes-to-test",
    response_model=ExamResponse,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("15/minute")
async def notes_to_test(
    request: Request,
    payload: NotesToTestRequest,
    current_user: User = Depends(
        require_roles(UserRole.STUDENT, UserRole.TEACHER, UserRole.DIRECTOR)
    ),
    db: AsyncSession = Depends(get_db),
) -> ExamResponse:
    if current_user.school_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Foydalanuvchi maktabga biriktirilmagan.",
        )

    subject = (
        await db.execute(select(Subject).where(Subject.id == payload.subject_id))
    ).scalar_one_or_none()
    if subject is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Fan topilmadi.")
    ensure_same_school(current_user, subject.school_id)

    resolved_class_id = payload.class_id
    if resolved_class_id is None and current_user.role == UserRole.STUDENT:
        resolved_class_id = await get_student_active_class_id(db, current_user.id)

    ai_result = await ai_service.generate_exam_from_notes(
        subject_name=subject.name,
        title=payload.title,
        note_text=payload.note_text,
        image_reference_url=payload.image_reference_url,
    )

    note = NoteSubmission(
        school_id=subject.school_id,
        student_id=current_user.id,
        subject_id=subject.id,
        class_id=resolved_class_id,
        title=payload.title.strip(),
        note_text=payload.note_text,
        image_reference_url=payload.image_reference_url,
        ai_provider_used=ai_result.provider,
        generation_mode=ai_result.mode,
    )
    db.add(note)
    await db.flush()

    exam = Exam(
        school_id=subject.school_id,
        note_submission_id=note.id,
        subject_id=subject.id,
        class_id=resolved_class_id,
        created_by_id=current_user.id,
        student_id=current_user.id if current_user.role == UserRole.STUDENT else None,
        title=f"AI Test: {payload.title.strip()}",
        description=f"{subject.name} konspekti asosida avtomatik yaratilgan 10 savollik test.",
        max_violations=payload.max_violations,
        time_limit_minutes=payload.time_limit_minutes,
        ai_provider_used=ai_result.provider,
        generation_mode=ai_result.mode,
    )
    db.add(exam)
    await db.flush()

    created_questions: list[ExamQuestion] = []
    for idx, q in enumerate(ai_result.data.questions, start=1):
        eq = ExamQuestion(
            exam_id=exam.id,
            question_index=idx,
            question_text=q.question_text,
            options=q.options,
            correct_option_index=q.correct_option_index,
            explanation=q.explanation,
        )
        db.add(eq)
        created_questions.append(eq)
    await db.flush()

    active_attempt_id: int | None = None
    if current_user.role == UserRole.STUDENT:
        attempt = ExamAttempt(
            exam_id=exam.id,
            student_id=current_user.id,
            status=ExamStatus.IN_PROGRESS,
            total_questions=len(created_questions),
        )
        db.add(attempt)
        await db.flush()
        active_attempt_id = attempt.id

    await db.commit()
    await db.refresh(exam)

    return ExamResponse(
        id=exam.id,
        school_id=exam.school_id,
        note_submission_id=exam.note_submission_id,
        subject_id=exam.subject_id,
        class_id=exam.class_id,
        created_by_id=exam.created_by_id,
        student_id=exam.student_id,
        title=exam.title,
        description=exam.description,
        max_violations=exam.max_violations,
        time_limit_minutes=exam.time_limit_minutes,
        ai_provider_used=exam.ai_provider_used,
        generation_mode=exam.generation_mode,
        created_at=exam.created_at,
        questions=[ExamQuestionPublic.model_validate(q) for q in created_questions],
        active_attempt_id=active_attempt_id,
    )


@router.get("/exams/{exam_id}", response_model=ExamResponse)
async def get_exam_detail(
    exam_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ExamResponse:
    exam = (await db.execute(select(Exam).where(Exam.id == exam_id))).scalar_one_or_none()
    if exam is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Imtihon topilmadi.")
    ensure_same_school(current_user, exam.school_id)

    questions = list(
        (
            await db.execute(
                select(ExamQuestion)
                .where(ExamQuestion.exam_id == exam_id)
                .order_by(ExamQuestion.question_index.asc())
            )
        )
        .scalars()
        .all()
    )

    active_attempt_id: int | None = None
    if current_user.role == UserRole.STUDENT:
        att = (
            await db.execute(
                select(ExamAttempt)
                .where(
                    ExamAttempt.exam_id == exam_id,
                    ExamAttempt.student_id == current_user.id,
                )
                .order_by(ExamAttempt.id.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        if att is not None:
            active_attempt_id = att.id

    return ExamResponse(
        id=exam.id,
        school_id=exam.school_id,
        note_submission_id=exam.note_submission_id,
        subject_id=exam.subject_id,
        class_id=exam.class_id,
        created_by_id=exam.created_by_id,
        student_id=exam.student_id,
        title=exam.title,
        description=exam.description,
        max_violations=exam.max_violations,
        time_limit_minutes=exam.time_limit_minutes,
        ai_provider_used=exam.ai_provider_used,
        generation_mode=exam.generation_mode,
        created_at=exam.created_at,
        questions=[ExamQuestionPublic.model_validate(q) for q in questions],
        active_attempt_id=active_attempt_id,
    )


async def _get_or_create_student_attempt(
    db: AsyncSession,
    exam: Exam,
    student_id: int,
    total_questions: int,
) -> ExamAttempt:
    attempt = (
        await db.execute(
            select(ExamAttempt)
            .where(ExamAttempt.exam_id == exam.id, ExamAttempt.student_id == student_id)
            .order_by(ExamAttempt.id.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if attempt is None:
        attempt = ExamAttempt(
            exam_id=exam.id,
            student_id=student_id,
            status=ExamStatus.IN_PROGRESS,
            total_questions=total_questions,
        )
        db.add(attempt)
        await db.flush()
    return attempt


@router.post("/exams/{exam_id}/submit", response_model=ExamAttemptResponse)
async def submit_exam(
    exam_id: int,
    payload: ExamSubmitRequest,
    current_user: User = Depends(require_roles(UserRole.STUDENT)),
    db: AsyncSession = Depends(get_db),
) -> ExamAttemptResponse:
    exam = (await db.execute(select(Exam).where(Exam.id == exam_id))).scalar_one_or_none()
    if exam is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Imtihon topilmadi.")
    ensure_same_school(current_user, exam.school_id)

    questions = list(
        (
            await db.execute(
                select(ExamQuestion)
                .where(ExamQuestion.exam_id == exam_id)
                .order_by(ExamQuestion.question_index.asc())
            )
        )
        .scalars()
        .all()
    )
    if not questions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Imtihon savollari mavjud emas.",
        )

    attempt = await _get_or_create_student_attempt(db, exam, current_user.id, len(questions))
    if attempt.status == ExamStatus.TERMINATED_ANTICHEAT:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Ushbu imtihon AI Anti-Cheat qoidabuzarligi sababli bloklangan.",
        )
    if attempt.status == ExamStatus.SUBMITTED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ushbu imtihon allaqachon topshirilgan.",
        )

    correct_count = 0
    normalized_answers: dict[str, int] = {}
    for q in questions:
        selected = payload.answers.get(str(q.id))
        if selected is None:
            selected = payload.answers.get(str(q.question_index))
        if selected is not None:
            normalized_answers[str(q.id)] = int(selected)
            if int(selected) == q.correct_option_index:
                correct_count += 1

    total = len(questions)
    score_percent = round((correct_count / total) * 100.0, 2)
    grade_eq = _score_percent_to_grade(score_percent)
    xp_earned = 20 + (correct_count * 5)

    attempt.answers = normalized_answers
    attempt.correct_count = correct_count
    attempt.total_questions = total
    attempt.score_percent = score_percent
    attempt.grade_equivalent = grade_eq
    attempt.status = ExamStatus.SUBMITTED
    attempt.submitted_at = datetime.now(timezone.utc)

    await record_student_activity(
        db,
        student_id=current_user.id,
        xp_delta=xp_earned,
        increment_exams=True,
    )

    await db.commit()
    await db.refresh(attempt)
    return ExamAttemptResponse(
        **ExamAttemptResponse.model_validate(attempt).model_dump(exclude={"xp_earned"}),
        xp_earned=xp_earned,
    )


@router.post("/exams/{exam_id}/violation", response_model=AntiCheatViolationResponse)
async def record_anticheat_violation(
    exam_id: int,
    payload: AntiCheatViolationRequest,
    current_user: User = Depends(require_roles(UserRole.STUDENT)),
    db: AsyncSession = Depends(get_db),
) -> AntiCheatViolationResponse:
    """AI Anti-Cheat violation recorder — locks exam at threshold and alerts teachers."""
    exam = (await db.execute(select(Exam).where(Exam.id == exam_id))).scalar_one_or_none()
    if exam is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Imtihon topilmadi.")
    ensure_same_school(current_user, exam.school_id)

    q_count = len(
        (await db.execute(select(ExamQuestion.id).where(ExamQuestion.exam_id == exam_id)))
        .scalars()
        .all()
    )
    attempt = await _get_or_create_student_attempt(db, exam, current_user.id, q_count)

    if attempt.status == ExamStatus.SUBMITTED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Imtihon allaqachon yakunlangan.",
        )

    violation = AntiCheatViolation(
        attempt_id=attempt.id,
        exam_id=exam.id,
        student_id=current_user.id,
        violation_type=payload.violation_type,
        details=payload.details,
    )
    db.add(violation)
    attempt.violation_count += 1
    await db.flush()

    terminated = False
    teacher_notified = False
    if attempt.violation_count >= exam.max_violations:
        attempt.status = ExamStatus.TERMINATED_ANTICHEAT
        attempt.terminated_reason = (
            f"AI Anti-Cheat chegarasi ({exam.max_violations}) buzildi: {payload.violation_type.value}."
        )
        attempt.submitted_at = datetime.now(timezone.utc)
        attempt.score_percent = 0.0
        attempt.grade_equivalent = 2.0
        terminated = True

        # Find teachers to alert: subject teachers for this class, homeroom teacher, and exam creator if teacher
        teacher_ids: set[int] = set()
        if exam.class_id is not None:
            sa_res = await db.execute(
                select(SubjectAssignment.teacher_id).where(
                    SubjectAssignment.class_id == exam.class_id,
                    SubjectAssignment.subject_id == exam.subject_id,
                )
            )
            teacher_ids.update(sa_res.scalars().all())

        homeroom_tid = await get_student_homeroom_teacher_id(db, current_user.id)
        if homeroom_tid is not None:
            teacher_ids.add(homeroom_tid)

        if exam.created_by_id != current_user.id:
            teacher_ids.add(exam.created_by_id)

        if teacher_ids:
            await bulk_create_notifications(
                db,
                recipient_ids=teacher_ids,
                sender_id=current_user.id,
                school_id=exam.school_id,
                notification_type=NotificationType.ANTICHEAT_ALERT,
                priority=NotificationPriority.CRITICAL,
                title=f"AI Anti-Cheat Ogohlantirish: {current_user.full_name}",
                message=(
                    f"{current_user.full_name} '{exam.title}' imtihonida {attempt.violation_count} marta "
                    f"qoidabuzarlik ({payload.violation_type.value}) qildi. Imtihon avtomatik bloklandi."
                ),
                metadata_json={
                    "exam_id": exam.id,
                    "attempt_id": attempt.id,
                    "student_id": current_user.id,
                    "violation_count": attempt.violation_count,
                },
            )
            teacher_notified = True

    await db.commit()
    await db.refresh(violation)

    return AntiCheatViolationResponse(
        violation_id=violation.id,
        attempt_id=attempt.id,
        exam_id=exam.id,
        violation_type=violation.violation_type,
        violation_count=attempt.violation_count,
        max_violations=exam.max_violations,
        attempt_status=attempt.status,
        exam_terminated=terminated,
        teacher_notified=teacher_notified,
        occurred_at=violation.occurred_at,
    )


# --- Online Spravka & AI Tutor ---


@router.post(
    "/ai/online-spravka",
    response_model=OnlineSpravkaResponse,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("15/minute")
async def submit_online_spravka(
    request: Request,
    payload: OnlineSpravkaCreateRequest,
    current_user: User = Depends(require_roles(UserRole.PARENT, UserRole.STUDENT)),
    db: AsyncSession = Depends(get_db),
) -> OnlineSpravkaResponse:
    if current_user.role == UserRole.STUDENT:
        target_student_id = current_user.id
    else:
        if payload.student_id is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Ota-ona uchun student_id kiritilishi shart.",
            )
        target_student_id = payload.student_id

    student = await ensure_student_access(db, current_user, target_student_id, allow_teachers=False)
    if student.school_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="O'quvchi maktabga biriktirilmagan.",
        )

    lesson: Lesson | None = None
    subject_name = "Umumiy fan"
    lesson_topic = payload.missed_topic_override or f"{payload.absence_date} kunidagi dars mavzusi"
    lesson_description: str | None = None
    resolved_subject_id = payload.subject_id

    if payload.lesson_id is not None:
        lesson = (
            await db.execute(select(Lesson).where(Lesson.id == payload.lesson_id))
        ).scalar_one_or_none()
        if lesson is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dars topilmadi.")
        lesson_topic = payload.missed_topic_override or lesson.topic
        lesson_description = lesson.description
        resolved_subject_id = lesson.subject_id

    if resolved_subject_id is not None:
        subj = (
            await db.execute(select(Subject).where(Subject.id == resolved_subject_id))
        ).scalar_one_or_none()
        if subj is not None:
            subject_name = subj.name

    ai_result = await ai_service.generate_spravka_catchup(
        subject_name=subject_name,
        lesson_topic=lesson_topic,
        lesson_description=lesson_description,
        absence_reason=payload.reason,
    )

    spravka = AbsenceSprava(
        school_id=student.school_id,
        student_id=student.id,
        submitted_by_id=current_user.id,
        lesson_id=lesson.id if lesson else None,
        subject_id=resolved_subject_id,
        absence_date=payload.absence_date,
        reason=payload.reason,
        document_reference=payload.document_reference,
        status=SpravaStatus.APPROVED,
        catchup_summary=ai_result.data.summary,
        ai_provider_used=ai_result.provider,
        generation_mode=ai_result.mode,
    )
    db.add(spravka)
    await db.flush()

    serialized_questions = [
        {
            "question_index": idx,
            "question_text": q.question_text,
            "options": q.options,
            "correct_option_index": q.correct_option_index,
            "explanation": q.explanation,
        }
        for idx, q in enumerate(ai_result.data.questions, start=1)
    ]

    quiz = CatchUpQuiz(
        spravka_id=spravka.id,
        student_id=student.id,
        topic=lesson_topic,
        questions=serialized_questions,
        is_completed=False,
    )
    db.add(quiz)

    # Mark attendance as EXCUSED for that date
    class_id = await get_student_active_class_id(db, student.id)
    att_log = AttendanceLog(
        school_id=student.school_id,
        student_id=student.id,
        class_id=class_id,
        attendance_date=payload.absence_date,
        check_in_time=datetime.now(timezone.utc),
        status=AttendanceStatus.EXCUSED,
        source="spravka",
        note=f"Online Spravka #{spravka.id}: {payload.reason}",
        recorded_by_id=current_user.id,
    )
    db.add(att_log)

    # Notify homeroom teacher and student/parents
    notify_ids: set[int] = {student.id}
    homeroom_tid = await get_student_homeroom_teacher_id(db, student.id)
    if homeroom_tid is not None:
        notify_ids.add(homeroom_tid)
    notify_ids.update(await get_linked_parent_ids(db, student.id))

    await bulk_create_notifications(
        db,
        recipient_ids=notify_ids,
        sender_id=current_user.id,
        school_id=student.school_id,
        notification_type=NotificationType.SPRAVKA,
        priority=NotificationPriority.NORMAL,
        title=f"Online Spravka qabul qilindi ({payload.absence_date})",
        message=(
            f"{student.full_name} uchun {payload.absence_date} sanasiga uzrli spravka rasmiylashtirildi "
            f"va AI Tutor tomonidan '{lesson_topic}' mavzusi bo'yicha 5 ta tushunish savoli tayyorlandi."
        ),
        metadata_json={"spravka_id": spravka.id, "student_id": student.id},
    )

    await db.commit()
    await db.refresh(spravka)
    await db.refresh(quiz)

    return OnlineSpravkaResponse(
        **OnlineSpravkaResponse.model_validate(spravka).model_dump(exclude={"catchup_quiz"}),
        catchup_quiz=_serialize_catchup_quiz(quiz, reveal_answers=False),
    )


@router.get("/ai/online-spravka", response_model=list[OnlineSpravkaResponse])
async def list_online_spravkas(
    student_id: int | None = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[OnlineSpravkaResponse]:
    stmt = select(AbsenceSprava).order_by(AbsenceSprava.created_at.desc())
    if current_user.role == UserRole.STUDENT:
        stmt = stmt.where(AbsenceSprava.student_id == current_user.id)
    elif current_user.role == UserRole.PARENT:
        if student_id is not None:
            await ensure_student_access(db, current_user, student_id)
            stmt = stmt.where(AbsenceSprava.student_id == student_id)
        else:
            from app.models.user_school import ParentStudentLink

            child_ids = list(
                (
                    await db.execute(
                        select(ParentStudentLink.student_id).where(
                            ParentStudentLink.parent_id == current_user.id
                        )
                    )
                )
                .scalars()
                .all()
            )
            stmt = stmt.where(AbsenceSprava.student_id.in_(child_ids or [-1]))
    else:
        if current_user.school_id is not None:
            stmt = stmt.where(AbsenceSprava.school_id == current_user.school_id)
        if student_id is not None:
            stmt = stmt.where(AbsenceSprava.student_id == student_id)

    spravkas = list((await db.execute(stmt)).scalars().all())
    if not spravkas:
        return []

    quizzes = {
        q.spravka_id: q
        for q in (
            await db.execute(
                select(CatchUpQuiz).where(CatchUpQuiz.spravka_id.in_([s.id for s in spravkas]))
            )
        )
        .scalars()
        .all()
    }

    results: list[OnlineSpravkaResponse] = []
    for sp in spravkas:
        quiz = quizzes.get(sp.id)
        reveal = bool(quiz and quiz.is_completed) or current_user.role in {
            UserRole.TEACHER,
            UserRole.DIRECTOR,
        }
        results.append(
            OnlineSpravkaResponse(
                **OnlineSpravkaResponse.model_validate(sp).model_dump(exclude={"catchup_quiz"}),
                catchup_quiz=_serialize_catchup_quiz(quiz, reveal_answers=reveal) if quiz else None,
            )
        )
    return results


@router.post("/ai/online-spravka/{spravka_id}/complete-quiz", response_model=CatchUpQuizResponse)
async def complete_catchup_quiz(
    spravka_id: int,
    payload: CatchUpQuizSubmitRequest,
    current_user: User = Depends(require_roles(UserRole.STUDENT)),
    db: AsyncSession = Depends(get_db),
) -> CatchUpQuizResponse:
    spravka = (
        await db.execute(select(AbsenceSprava).where(AbsenceSprava.id == spravka_id))
    ).scalar_one_or_none()
    if spravka is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Spravka topilmadi.")
    if spravka.student_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Faqat o'zingizning AI Tutor topshirig'ingizni bajara olasiz.",
        )

    quiz = (
        await db.execute(select(CatchUpQuiz).where(CatchUpQuiz.spravka_id == spravka_id))
    ).scalar_one_or_none()
    if quiz is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Catch-up testi topilmadi.")
    if quiz.is_completed:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Catch-up testi allaqachon yakunlangan.",
        )

    correct = 0
    for idx, q in enumerate(quiz.questions):
        if idx < len(payload.answers) and payload.answers[idx] == q["correct_option_index"]:
            correct += 1

    total = max(1, len(quiz.questions))
    score_percent = round((correct / total) * 100.0, 2)

    quiz.student_answers = payload.answers
    quiz.score_percent = score_percent
    quiz.is_completed = True
    quiz.completed_at = datetime.now(timezone.utc)
    spravka.status = SpravaStatus.COMPLETED

    await record_student_activity(
        db,
        student_id=current_user.id,
        xp_delta=25 + (correct * 5),
        increment_tasks=True,
    )

    await db.commit()
    await db.refresh(quiz)
    return _serialize_catchup_quiz(quiz, reveal_answers=True)
