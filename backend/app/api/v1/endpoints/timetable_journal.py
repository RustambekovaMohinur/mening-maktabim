from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import (
    ensure_same_school,
    ensure_student_access,
    get_current_user,
    require_roles,
)
from app.db.session import get_db
from app.models.academic import (
    Grade,
    Homework,
    HomeworkSubmission,
    Lesson,
    TeacherLeaveRequest,
    TimetableSlot,
)
from app.models.enums import (
    HomeworkSubmissionStatus,
    LeaveStatus,
    NotificationPriority,
    NotificationType,
    UserRole,
)
from app.models.user_school import ClassGroup, ParentStudentLink, Subject, User
from app.schemas.academic import (
    GradeCreate,
    GradeResponse,
    GradeUpdate,
    HomeworkCreate,
    HomeworkResponse,
    HomeworkSubmissionCreate,
    HomeworkSubmissionGradeRequest,
    HomeworkSubmissionResponse,
    LessonCreate,
    LessonResponse,
    LessonUpdate,
    TeacherLeaveCreate,
    TeacherLeaveResponse,
    TeacherLeaveReview,
    TimetableSlotCreate,
    TimetableSlotResponse,
    TimetableSlotUpdate,
)
from app.services.gamification_service import record_student_activity
from app.services.notification_service import (
    bulk_create_notifications,
    create_notification,
    get_class_student_ids,
    get_linked_parent_ids,
    get_school_director_ids,
    get_student_active_class_id,
)

router = APIRouter(tags=["Timetable, Electronic Journal & Grades"])


def _serialize_grade_for_viewer(grade: Grade, viewer: User) -> GradeResponse:
    """Mask score and comment if grade is an unrevealed mystery grade ('Sirli baho')."""
    data = GradeResponse.model_validate(grade)
    if grade.is_mystery and not grade.is_revealed and viewer.role in {
        UserRole.STUDENT,
        UserRole.PARENT,
    }:
        data.score = None
        data.comment = "Sirli baho! Ko'rish uchun 'Sirli bahoni ochish' tugmasini bosing."
    return data


# --- Jonli Raspisaniye (Timetable) ---


@router.post(
    "/timetable",
    response_model=TimetableSlotResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_timetable_slot(
    payload: TimetableSlotCreate,
    current_user: User = Depends(require_roles(UserRole.DIRECTOR, UserRole.TEACHER)),
    db: AsyncSession = Depends(get_db),
) -> TimetableSlotResponse:
    cg = (
        await db.execute(select(ClassGroup).where(ClassGroup.id == payload.class_id))
    ).scalar_one_or_none()
    if cg is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sinf topilmadi.")
    ensure_same_school(current_user, cg.school_id)

    subj = (
        await db.execute(select(Subject).where(Subject.id == payload.subject_id))
    ).scalar_one_or_none()
    if subj is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Fan topilmadi.")

    teacher = (
        await db.execute(
            select(User).where(User.id == payload.teacher_id, User.role == UserRole.TEACHER)
        )
    ).scalar_one_or_none()
    if teacher is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="O'qituvchi topilmadi.")

    slot = TimetableSlot(
        school_id=cg.school_id,
        class_id=payload.class_id,
        subject_id=payload.subject_id,
        teacher_id=payload.teacher_id,
        day_of_week=payload.day_of_week,
        period_number=payload.period_number,
        start_time=payload.start_time,
        end_time=payload.end_time,
        room=payload.room,
        is_active=True,
    )
    db.add(slot)
    await db.commit()
    await db.refresh(slot)

    return TimetableSlotResponse(
        **TimetableSlotResponse.model_validate(slot).model_dump(
            exclude={"subject_name", "teacher_name", "class_name"}
        ),
        subject_name=subj.name,
        teacher_name=teacher.full_name,
        class_name=cg.name,
    )


@router.get("/timetable", response_model=list[TimetableSlotResponse])
async def list_timetable(
    class_id: int | None = Query(default=None),
    teacher_id: int | None = Query(default=None),
    day_of_week: int | None = Query(default=None, ge=1, le=6),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[TimetableSlotResponse]:
    resolved_class_id = class_id
    if current_user.role == UserRole.STUDENT and resolved_class_id is None:
        resolved_class_id = await get_student_active_class_id(db, current_user.id)

    stmt = (
        select(TimetableSlot, Subject.name, User.full_name, ClassGroup.name)
        .join(Subject, Subject.id == TimetableSlot.subject_id)
        .join(User, User.id == TimetableSlot.teacher_id)
        .join(ClassGroup, ClassGroup.id == TimetableSlot.class_id)
        .where(TimetableSlot.is_active.is_(True))
        .order_by(TimetableSlot.day_of_week.asc(), TimetableSlot.period_number.asc())
    )
    if current_user.school_id is not None:
        stmt = stmt.where(TimetableSlot.school_id == current_user.school_id)
    if resolved_class_id is not None:
        stmt = stmt.where(TimetableSlot.class_id == resolved_class_id)
    if teacher_id is not None:
        stmt = stmt.where(TimetableSlot.teacher_id == teacher_id)
    if day_of_week is not None:
        stmt = stmt.where(TimetableSlot.day_of_week == day_of_week)

    rows = (await db.execute(stmt)).all()
    results: list[TimetableSlotResponse] = []
    for slot, subj_name, teacher_name, cls_name in rows:
        base = TimetableSlotResponse.model_validate(slot).model_dump(
            exclude={"subject_name", "teacher_name", "class_name"}
        )
        results.append(
            TimetableSlotResponse(
                **base,
                subject_name=subj_name,
                teacher_name=teacher_name,
                class_name=cls_name,
            )
        )
    return results


@router.patch("/timetable/{slot_id}", response_model=TimetableSlotResponse)
async def update_timetable_slot(
    slot_id: int,
    payload: TimetableSlotUpdate,
    current_user: User = Depends(require_roles(UserRole.DIRECTOR)),
    db: AsyncSession = Depends(get_db),
) -> TimetableSlotResponse:
    slot = (
        await db.execute(select(TimetableSlot).where(TimetableSlot.id == slot_id))
    ).scalar_one_or_none()
    if slot is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dars jadvali uyasi topilmadi.")
    ensure_same_school(current_user, slot.school_id)

    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(slot, field, val)
    if slot.end_time <= slot.start_time:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="end_time start_time dan keyin bo'lishi kerak.",
        )

    await db.commit()
    await db.refresh(slot)
    return TimetableSlotResponse.model_validate(slot)


@router.delete("/timetable/{slot_id}", status_code=status.HTTP_200_OK)
async def delete_timetable_slot(
    slot_id: int,
    current_user: User = Depends(require_roles(UserRole.DIRECTOR)),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    slot = (
        await db.execute(select(TimetableSlot).where(TimetableSlot.id == slot_id))
    ).scalar_one_or_none()
    if slot is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dars jadvali uyasi topilmadi.")
    ensure_same_school(current_user, slot.school_id)
    slot.is_active = False
    await db.commit()
    return {"detail": "Dars jadvali uyasi o'chirildi."}


# --- Lessons ---


@router.post("/lessons", response_model=LessonResponse, status_code=status.HTTP_201_CREATED)
async def create_lesson(
    payload: LessonCreate,
    current_user: User = Depends(require_roles(UserRole.DIRECTOR, UserRole.TEACHER)),
    db: AsyncSession = Depends(get_db),
) -> LessonResponse:
    cg = (
        await db.execute(select(ClassGroup).where(ClassGroup.id == payload.class_id))
    ).scalar_one_or_none()
    if cg is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sinf topilmadi.")
    ensure_same_school(current_user, cg.school_id)

    teacher_id = payload.teacher_id or current_user.id
    lesson = Lesson(
        school_id=cg.school_id,
        class_id=payload.class_id,
        subject_id=payload.subject_id,
        teacher_id=teacher_id,
        timetable_slot_id=payload.timetable_slot_id,
        lesson_date=payload.lesson_date,
        topic=payload.topic.strip(),
        description=payload.description,
        materials_url=payload.materials_url,
    )
    db.add(lesson)
    await db.commit()
    await db.refresh(lesson)
    return LessonResponse.model_validate(lesson)


@router.get("/lessons", response_model=list[LessonResponse])
async def list_lessons(
    class_id: int | None = Query(default=None),
    subject_id: int | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[LessonResponse]:
    stmt = select(Lesson).order_by(Lesson.lesson_date.desc(), Lesson.id.desc())
    if current_user.school_id is not None:
        stmt = stmt.where(Lesson.school_id == current_user.school_id)
    if class_id is not None:
        stmt = stmt.where(Lesson.class_id == class_id)
    elif current_user.role == UserRole.STUDENT:
        stu_cls = await get_student_active_class_id(db, current_user.id)
        if stu_cls is not None:
            stmt = stmt.where(Lesson.class_id == stu_cls)
    if subject_id is not None:
        stmt = stmt.where(Lesson.subject_id == subject_id)

    lessons = list((await db.execute(stmt)).scalars().all())
    return [LessonResponse.model_validate(l) for l in lessons]


@router.patch("/lessons/{lesson_id}", response_model=LessonResponse)
async def update_lesson(
    lesson_id: int,
    payload: LessonUpdate,
    current_user: User = Depends(require_roles(UserRole.DIRECTOR, UserRole.TEACHER)),
    db: AsyncSession = Depends(get_db),
) -> LessonResponse:
    lesson = (await db.execute(select(Lesson).where(Lesson.id == lesson_id))).scalar_one_or_none()
    if lesson is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dars topilmadi.")
    ensure_same_school(current_user, lesson.school_id)

    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(lesson, field, val)
    await db.commit()
    await db.refresh(lesson)
    return LessonResponse.model_validate(lesson)


# --- Homework & Submissions ---


@router.post("/homework", response_model=HomeworkResponse, status_code=status.HTTP_201_CREATED)
async def create_homework(
    payload: HomeworkCreate,
    current_user: User = Depends(require_roles(UserRole.TEACHER, UserRole.DIRECTOR)),
    db: AsyncSession = Depends(get_db),
) -> HomeworkResponse:
    cg = (
        await db.execute(select(ClassGroup).where(ClassGroup.id == payload.class_id))
    ).scalar_one_or_none()
    if cg is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sinf topilmadi.")
    ensure_same_school(current_user, cg.school_id)

    hw = Homework(
        school_id=cg.school_id,
        lesson_id=payload.lesson_id,
        class_id=payload.class_id,
        subject_id=payload.subject_id,
        teacher_id=current_user.id,
        title=payload.title.strip(),
        description=payload.description,
        due_date=payload.due_date,
        max_score=payload.max_score,
    )
    db.add(hw)
    await db.flush()

    student_ids = await get_class_student_ids(db, payload.class_id)
    if student_ids:
        await bulk_create_notifications(
            db,
            recipient_ids=student_ids,
            sender_id=current_user.id,
            school_id=cg.school_id,
            notification_type=NotificationType.HOMEWORK,
            priority=NotificationPriority.NORMAL,
            title=f"Yangi uyga vazifa: {hw.title}",
            message=f"{current_user.full_name} yangi uyga vazifa berdi. Muddat: {hw.due_date.strftime('%Y-%m-%d %H:%M')}.",
            metadata_json={"homework_id": hw.id, "class_id": hw.class_id},
        )

    await db.commit()
    await db.refresh(hw)
    return HomeworkResponse.model_validate(hw)


@router.get("/homework", response_model=list[HomeworkResponse])
async def list_homework(
    class_id: int | None = Query(default=None),
    subject_id: int | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[HomeworkResponse]:
    stmt = select(Homework).order_by(Homework.due_date.desc())
    if current_user.school_id is not None:
        stmt = stmt.where(Homework.school_id == current_user.school_id)
    if class_id is not None:
        stmt = stmt.where(Homework.class_id == class_id)
    elif current_user.role == UserRole.STUDENT:
        stu_cls = await get_student_active_class_id(db, current_user.id)
        if stu_cls is not None:
            stmt = stmt.where(Homework.class_id == stu_cls)
    if subject_id is not None:
        stmt = stmt.where(Homework.subject_id == subject_id)

    items = list((await db.execute(stmt)).scalars().all())
    return [HomeworkResponse.model_validate(h) for h in items]


@router.post(
    "/homework/{homework_id}/submit",
    response_model=HomeworkSubmissionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def submit_homework(
    homework_id: int,
    payload: HomeworkSubmissionCreate,
    current_user: User = Depends(require_roles(UserRole.STUDENT)),
    db: AsyncSession = Depends(get_db),
) -> HomeworkSubmissionResponse:
    hw = (await db.execute(select(Homework).where(Homework.id == homework_id))).scalar_one_or_none()
    if hw is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Uyga vazifa topilmadi.")
    ensure_same_school(current_user, hw.school_id)

    existing_res = await db.execute(
        select(HomeworkSubmission).where(
            HomeworkSubmission.homework_id == homework_id,
            HomeworkSubmission.student_id == current_user.id,
        )
    )
    existing = existing_res.scalar_one_or_none()
    if existing is not None:
        existing.content_text = payload.content_text
        existing.attachment_url = payload.attachment_url
        existing.status = HomeworkSubmissionStatus.SUBMITTED
        existing.submitted_at = datetime.now(timezone.utc)
        submission = existing
    else:
        submission = HomeworkSubmission(
            homework_id=homework_id,
            student_id=current_user.id,
            content_text=payload.content_text,
            attachment_url=payload.attachment_url,
            status=HomeworkSubmissionStatus.SUBMITTED,
        )
        db.add(submission)
        await record_student_activity(
            db,
            student_id=current_user.id,
            xp_delta=15,
            increment_tasks=True,
        )

    await db.commit()
    await db.refresh(submission)
    return HomeworkSubmissionResponse.model_validate(submission)


@router.get("/homework/{homework_id}/submissions", response_model=list[HomeworkSubmissionResponse])
async def list_homework_submissions(
    homework_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[HomeworkSubmissionResponse]:
    hw = (await db.execute(select(Homework).where(Homework.id == homework_id))).scalar_one_or_none()
    if hw is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Uyga vazifa topilmadi.")
    ensure_same_school(current_user, hw.school_id)

    stmt = select(HomeworkSubmission).where(HomeworkSubmission.homework_id == homework_id)
    if current_user.role == UserRole.STUDENT:
        stmt = stmt.where(HomeworkSubmission.student_id == current_user.id)
    elif current_user.role == UserRole.PARENT:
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
        stmt = stmt.where(HomeworkSubmission.student_id.in_(child_ids or [-1]))

    subs = list((await db.execute(stmt)).scalars().all())
    return [HomeworkSubmissionResponse.model_validate(s) for s in subs]


@router.post(
    "/homework/submissions/{submission_id}/grade",
    response_model=HomeworkSubmissionResponse,
)
async def grade_homework_submission(
    submission_id: int,
    payload: HomeworkSubmissionGradeRequest,
    current_user: User = Depends(require_roles(UserRole.TEACHER, UserRole.DIRECTOR)),
    db: AsyncSession = Depends(get_db),
) -> HomeworkSubmissionResponse:
    sub = (
        await db.execute(select(HomeworkSubmission).where(HomeworkSubmission.id == submission_id))
    ).scalar_one_or_none()
    if sub is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Topshiriq topilmadi.")

    sub.teacher_score = payload.teacher_score
    sub.teacher_feedback = payload.teacher_feedback
    sub.status = HomeworkSubmissionStatus.GRADED
    sub.graded_at = datetime.now(timezone.utc)

    await create_notification(
        db,
        recipient_id=sub.student_id,
        sender_id=current_user.id,
        school_id=current_user.school_id,
        notification_type=NotificationType.HOMEWORK,
        priority=NotificationPriority.NORMAL,
        title="Uyga vazifangiz baholandi",
        message=f"Ball: {payload.teacher_score}. Izoh: {payload.teacher_feedback or 'Izohsiz'}",
        metadata_json={"submission_id": sub.id, "homework_id": sub.homework_id},
    )

    await db.commit()
    await db.refresh(sub)
    return HomeworkSubmissionResponse.model_validate(sub)


# --- Grades & Sirli Baho ---


@router.post("/grades", response_model=GradeResponse, status_code=status.HTTP_201_CREATED)
async def create_grade(
    payload: GradeCreate,
    current_user: User = Depends(require_roles(UserRole.TEACHER, UserRole.DIRECTOR)),
    db: AsyncSession = Depends(get_db),
) -> GradeResponse:
    student = (
        await db.execute(
            select(User).where(User.id == payload.student_id, User.role == UserRole.STUDENT)
        )
    ).scalar_one_or_none()
    if student is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="O'quvchi topilmadi.")

    cg = (
        await db.execute(select(ClassGroup).where(ClassGroup.id == payload.class_id))
    ).scalar_one_or_none()
    if cg is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sinf topilmadi.")
    ensure_same_school(current_user, cg.school_id)

    grade = Grade(
        school_id=cg.school_id,
        student_id=payload.student_id,
        class_id=payload.class_id,
        subject_id=payload.subject_id,
        teacher_id=current_user.id,
        lesson_id=payload.lesson_id,
        grade_type=payload.grade_type,
        score=payload.score,
        quarter=payload.quarter,
        comment=payload.comment,
        is_mystery=payload.is_mystery,
        is_revealed=not payload.is_mystery,
        revealed_at=None if payload.is_mystery else datetime.now(timezone.utc),
    )
    db.add(grade)
    await db.flush()

    parent_ids = await get_linked_parent_ids(db, student.id)
    if payload.is_mystery:
        await create_notification(
            db,
            recipient_id=student.id,
            sender_id=current_user.id,
            school_id=cg.school_id,
            notification_type=NotificationType.MYSTERY_GRADE,
            priority=NotificationPriority.NORMAL,
            title="Sizga 'Sirli baho' qo'yildi!",
            message=f"{current_user.full_name} sizga sirli baho qo'ydi. Uni ochish uchun ilovaga kiring!",
            metadata_json={"grade_id": grade.id},
        )
    else:
        await bulk_create_notifications(
            db,
            recipient_ids=[student.id, *parent_ids],
            sender_id=current_user.id,
            school_id=cg.school_id,
            notification_type=NotificationType.GRADE,
            priority=NotificationPriority.NORMAL,
            title=f"Yangi baho: {payload.score}",
            message=f"{student.full_name} ga {current_user.full_name} tomonidan {payload.score} baho qo'yildi.",
            metadata_json={"grade_id": grade.id, "score": payload.score},
        )

    await db.commit()
    await db.refresh(grade)
    return _serialize_grade_for_viewer(grade, current_user)


@router.get("/grades", response_model=list[GradeResponse])
async def list_grades(
    student_id: int | None = Query(default=None),
    class_id: int | None = Query(default=None),
    subject_id: int | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[GradeResponse]:
    stmt = select(Grade).order_by(Grade.graded_at.desc())

    if current_user.role == UserRole.STUDENT:
        stmt = stmt.where(Grade.student_id == current_user.id)
    elif current_user.role == UserRole.PARENT:
        if student_id is not None:
            await ensure_student_access(db, current_user, student_id)
            stmt = stmt.where(Grade.student_id == student_id)
        else:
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
            stmt = stmt.where(Grade.student_id.in_(child_ids or [-1]))
    else:
        if current_user.school_id is not None:
            stmt = stmt.where(Grade.school_id == current_user.school_id)
        if student_id is not None:
            stmt = stmt.where(Grade.student_id == student_id)
        if class_id is not None:
            stmt = stmt.where(Grade.class_id == class_id)

    if subject_id is not None:
        stmt = stmt.where(Grade.subject_id == subject_id)

    grades = list((await db.execute(stmt)).scalars().all())
    return [_serialize_grade_for_viewer(g, current_user) for g in grades]


@router.patch("/grades/{grade_id}", response_model=GradeResponse)
async def update_grade(
    grade_id: int,
    payload: GradeUpdate,
    current_user: User = Depends(require_roles(UserRole.TEACHER, UserRole.DIRECTOR)),
    db: AsyncSession = Depends(get_db),
) -> GradeResponse:
    grade = (await db.execute(select(Grade).where(Grade.id == grade_id))).scalar_one_or_none()
    if grade is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Baho topilmadi.")
    ensure_same_school(current_user, grade.school_id)

    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(grade, field, val)
    await db.commit()
    await db.refresh(grade)
    return _serialize_grade_for_viewer(grade, current_user)


# --- Teacher Leave & Substitute / Class Alert ---


@router.post(
    "/teacher-leaves",
    response_model=TeacherLeaveResponse,
    status_code=status.HTTP_201_CREATED,
)
async def submit_teacher_leave(
    payload: TeacherLeaveCreate,
    current_user: User = Depends(require_roles(UserRole.TEACHER)),
    db: AsyncSession = Depends(get_db),
) -> TeacherLeaveResponse:
    if current_user.school_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="O'qituvchi maktabga biriktirilmagan.",
        )

    leave = TeacherLeaveRequest(
        school_id=current_user.school_id,
        teacher_id=current_user.id,
        leave_date=payload.leave_date,
        period_numbers=sorted(set(payload.period_numbers)),
        reason=payload.reason,
        substitute_teacher_id=payload.substitute_teacher_id,
        status=LeaveStatus.PENDING,
    )
    db.add(leave)
    await db.flush()

    director_ids = await get_school_director_ids(db, current_user.school_id)
    notifs = await bulk_create_notifications(
        db,
        recipient_ids=director_ids,
        sender_id=current_user.id,
        school_id=current_user.school_id,
        notification_type=NotificationType.LEAVE_ALERT,
        priority=NotificationPriority.HIGH,
        title=f"O'qituvchi ruxsat so'rovi: {current_user.full_name}",
        message=(
            f"{current_user.full_name} {payload.leave_date} sanasidagi "
            f"{leave.period_numbers}-soat darslar uchun ruxsat so'radi. Sabab: {payload.reason}"
        ),
        metadata_json={"leave_request_id": leave.id},
    )

    await db.commit()
    await db.refresh(leave)
    return TeacherLeaveResponse(
        **TeacherLeaveResponse.model_validate(leave).model_dump(exclude={"notified_users_count"}),
        notified_users_count=len(notifs),
    )


@router.get("/teacher-leaves", response_model=list[TeacherLeaveResponse])
async def list_teacher_leaves(
    status_filter: LeaveStatus | None = Query(default=None),
    current_user: User = Depends(require_roles(UserRole.DIRECTOR, UserRole.TEACHER)),
    db: AsyncSession = Depends(get_db),
) -> list[TeacherLeaveResponse]:
    stmt = select(TeacherLeaveRequest).order_by(TeacherLeaveRequest.created_at.desc())
    if current_user.school_id is not None:
        stmt = stmt.where(TeacherLeaveRequest.school_id == current_user.school_id)
    if current_user.role == UserRole.TEACHER:
        stmt = stmt.where(TeacherLeaveRequest.teacher_id == current_user.id)
    if status_filter is not None:
        stmt = stmt.where(TeacherLeaveRequest.status == status_filter)
    rows = list((await db.execute(stmt)).scalars().all())
    return [TeacherLeaveResponse.model_validate(r) for r in rows]


@router.patch("/teacher-leaves/{leave_id}/review", response_model=TeacherLeaveResponse)
async def review_teacher_leave(
    leave_id: int,
    payload: TeacherLeaveReview,
    current_user: User = Depends(require_roles(UserRole.DIRECTOR)),
    db: AsyncSession = Depends(get_db),
) -> TeacherLeaveResponse:
    leave = (
        await db.execute(select(TeacherLeaveRequest).where(TeacherLeaveRequest.id == leave_id))
    ).scalar_one_or_none()
    if leave is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ruxsat so'rovi topilmadi.")
    ensure_same_school(current_user, leave.school_id)

    leave.status = payload.status
    if payload.substitute_teacher_id is not None:
        leave.substitute_teacher_id = payload.substitute_teacher_id
    leave.review_note = payload.review_note
    leave.reviewed_by_id = current_user.id
    leave.reviewed_at = datetime.now(timezone.utc)

    teacher = (await db.execute(select(User).where(User.id == leave.teacher_id))).scalar_one_or_none()
    teacher_name = teacher.full_name if teacher else f"O'qituvchi #{leave.teacher_id}"

    sub_name: str | None = None
    if leave.substitute_teacher_id is not None:
        sub_user = (
            await db.execute(select(User).where(User.id == leave.substitute_teacher_id))
        ).scalar_one_or_none()
        sub_name = sub_user.full_name if sub_user else None

    notified_ids: set[int] = {leave.teacher_id}
    if leave.substitute_teacher_id:
        notified_ids.add(leave.substitute_teacher_id)

    # Notify affected students, their parents, and school admin/directors when approved
    affected_student_ids: set[int] = set()
    affected_parent_ids: set[int] = set()
    if payload.status == LeaveStatus.APPROVED:
        day_of_week = leave.leave_date.isoweekday()
        slots_res = await db.execute(
            select(TimetableSlot).where(
                TimetableSlot.teacher_id == leave.teacher_id,
                TimetableSlot.day_of_week == day_of_week,
                TimetableSlot.period_number.in_(leave.period_numbers),
                TimetableSlot.is_active.is_(True),
            )
        )
        affected_class_ids = {s.class_id for s in slots_res.scalars().all()}
        for cid in affected_class_ids:
            s_ids = await get_class_student_ids(db, cid)
            affected_student_ids.update(s_ids)
        for sid in affected_student_ids:
            p_ids = await get_linked_parent_ids(db, sid)
            affected_parent_ids.update(p_ids)

    all_admin_ids = set(await get_school_director_ids(db, leave.school_id))
    notifs_created = 0

    # 1. Notify requesting teacher & substitute
    decision_uz = "tasdiqlandi" if payload.status == LeaveStatus.APPROVED else "rad etildi"
    t_notifs = await bulk_create_notifications(
        db,
        recipient_ids=notified_ids | all_admin_ids,
        sender_id=current_user.id,
        school_id=leave.school_id,
        notification_type=NotificationType.LEAVE_ALERT,
        priority=NotificationPriority.HIGH,
        title=f"O'qituvchi ruxsat so'rovi {decision_uz}",
        message=(
            f"{teacher_name} ning {leave.leave_date} sanasidagi ({leave.period_numbers}-soat) "
            f"ruxsat so'rovi {decision_uz}."
            + (f" O'rinbosar: {sub_name}." if sub_name else "")
            + (f" Izoh: {payload.review_note}" if payload.review_note else "")
        ),
        metadata_json={"leave_request_id": leave.id, "status": payload.status.value},
    )
    notifs_created += len(t_notifs)

    # 2. Notify affected students & parents on approval
    if payload.status == LeaveStatus.APPROVED and (affected_student_ids or affected_parent_ids):
        sub_text = (
            f"O'rniga {sub_name} dars o'tadi."
            if sub_name
            else "Dars o'zgarishi yoki bo'sh soat ('oyna') bo'lishi mumkin."
        )
        c_notifs = await bulk_create_notifications(
            db,
            recipient_ids=affected_student_ids | affected_parent_ids,
            sender_id=current_user.id,
            school_id=leave.school_id,
            notification_type=NotificationType.LEAVE_ALERT,
            priority=NotificationPriority.HIGH,
            title=f"Dars jadvali o'zgarishi ({leave.leave_date})",
            message=(
                f"{teacher_name} {leave.leave_date} kuni {leave.period_numbers}-soat darslarda "
                f"qatnasha olmaydi. {sub_text}"
            ),
            metadata_json={
                "leave_request_id": leave.id,
                "leave_date": leave.leave_date.isoformat(),
                "periods": leave.period_numbers,
                "substitute_teacher_id": leave.substitute_teacher_id,
            },
        )
        notifs_created += len(c_notifs)

    await db.commit()
    await db.refresh(leave)
    return TeacherLeaveResponse(
        **TeacherLeaveResponse.model_validate(leave).model_dump(exclude={"notified_users_count"}),
        notified_users_count=notifs_created,
    )
