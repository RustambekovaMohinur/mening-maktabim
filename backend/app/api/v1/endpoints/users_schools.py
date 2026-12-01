from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import (
    ensure_same_school,
    get_current_user,
    is_parent_of_student,
    require_roles,
)
from app.db.session import get_db
from app.models.enums import UserRole
from app.models.user_school import (
    ClassEnrollment,
    ClassGroup,
    ParentStudentLink,
    School,
    Subject,
    SubjectAssignment,
    User,
)
from app.schemas.auth import UserResponse
from app.schemas.users_schools import (
    ClassEnrollmentCreate,
    ClassEnrollmentResponse,
    ClassGroupCreate,
    ClassGroupResponse,
    ClassGroupUpdate,
    ParentStudentLinkCreate,
    ParentStudentLinkResponse,
    SchoolCreate,
    SchoolResponse,
    SchoolUpdate,
    SubjectAssignmentCreate,
    SubjectAssignmentResponse,
    SubjectCreate,
    SubjectResponse,
)

router = APIRouter(tags=["Schools, Users & Classes"])


# --- Schools ---


@router.post(
    "/schools",
    response_model=SchoolResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_school(
    payload: SchoolCreate,
    current_user: User = Depends(require_roles(UserRole.DIRECTOR)),
    db: AsyncSession = Depends(get_db),
) -> SchoolResponse:
    exists = await db.execute(select(School.id).where(School.code == payload.code))
    if exists.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ushbu kodli maktab allaqachon mavjud.",
        )

    school = School(**payload.model_dump())
    db.add(school)
    await db.flush()

    if current_user.school_id is None:
        current_user.school_id = school.id

    await db.commit()
    await db.refresh(school)
    return SchoolResponse.model_validate(school)


@router.get("/schools", response_model=list[SchoolResponse])
async def list_schools(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[SchoolResponse]:
    stmt = select(School).where(School.is_active.is_(True)).order_by(School.id.asc())
    if current_user.school_id is not None:
        stmt = stmt.where(School.id == current_user.school_id)
    schools = list((await db.execute(stmt)).scalars().all())
    return [SchoolResponse.model_validate(s) for s in schools]


@router.get("/schools/{school_id}", response_model=SchoolResponse)
async def get_school(
    school_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SchoolResponse:
    ensure_same_school(current_user, school_id)
    res = await db.execute(select(School).where(School.id == school_id))
    school = res.scalar_one_or_none()
    if school is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Maktab topilmadi.")
    return SchoolResponse.model_validate(school)


@router.patch("/schools/{school_id}", response_model=SchoolResponse)
async def update_school(
    school_id: int,
    payload: SchoolUpdate,
    current_user: User = Depends(require_roles(UserRole.DIRECTOR)),
    db: AsyncSession = Depends(get_db),
) -> SchoolResponse:
    ensure_same_school(current_user, school_id)
    res = await db.execute(select(School).where(School.id == school_id))
    school = res.scalar_one_or_none()
    if school is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Maktab topilmadi.")

    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(school, field, val)

    await db.commit()
    await db.refresh(school)
    return SchoolResponse.model_validate(school)


# --- Users ---


@router.get("/users", response_model=list[UserResponse])
async def list_users(
    role: UserRole | None = Query(default=None),
    current_user: User = Depends(require_roles(UserRole.DIRECTOR, UserRole.TEACHER)),
    db: AsyncSession = Depends(get_db),
) -> list[UserResponse]:
    stmt = select(User).order_by(User.full_name.asc())
    if current_user.school_id is not None:
        stmt = stmt.where(User.school_id == current_user.school_id)
    if role is not None:
        stmt = stmt.where(User.role == role)
    users = list((await db.execute(stmt)).scalars().all())
    return [UserResponse.model_validate(u) for u in users]


@router.get("/users/{user_id}", response_model=UserResponse)
async def get_user_detail(
    user_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> UserResponse:
    res = await db.execute(select(User).where(User.id == user_id))
    user = res.scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Foydalanuvchi topilmadi.")
    if current_user.id != user.id:
        if current_user.role == UserRole.PARENT:
            linked = await is_parent_of_student(db, current_user.id, user.id)
            if not linked:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Ruxsat yo'q.")
        elif current_user.role in {UserRole.DIRECTOR, UserRole.TEACHER}:
            if user.school_id is not None:
                ensure_same_school(current_user, user.school_id)
        else:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Ruxsat yo'q.")
    return UserResponse.model_validate(user)


# --- Parent-Student Linking ---


@router.post(
    "/links/parent-student",
    response_model=ParentStudentLinkResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_parent_student_link(
    payload: ParentStudentLinkCreate,
    current_user: User = Depends(require_roles(UserRole.DIRECTOR, UserRole.TEACHER)),
    db: AsyncSession = Depends(get_db),
) -> ParentStudentLinkResponse:
    parent = (
        await db.execute(
            select(User).where(User.id == payload.parent_id, User.role == UserRole.PARENT)
        )
    ).scalar_one_or_none()
    if parent is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ota-ona topilmadi.")

    student = (
        await db.execute(
            select(User).where(User.id == payload.student_id, User.role == UserRole.STUDENT)
        )
    ).scalar_one_or_none()
    if student is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="O'quvchi topilmadi.")

    if student.school_id is not None:
        ensure_same_school(current_user, student.school_id)

    exists = await db.execute(
        select(ParentStudentLink).where(
            ParentStudentLink.parent_id == payload.parent_id,
            ParentStudentLink.student_id == payload.student_id,
        )
    )
    if exists.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ota-ona va o'quvchi bog'lanishi allaqachon mavjud.",
        )

    link = ParentStudentLink(
        parent_id=payload.parent_id,
        student_id=payload.student_id,
        relationship_type=payload.relationship_type,
    )
    db.add(link)
    await db.commit()
    await db.refresh(link)
    return ParentStudentLinkResponse.model_validate(link)


@router.get("/links/parent-student", response_model=list[ParentStudentLinkResponse])
async def list_parent_student_links(
    parent_id: int | None = Query(default=None),
    student_id: int | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[ParentStudentLinkResponse]:
    stmt = select(ParentStudentLink)
    if current_user.role == UserRole.PARENT:
        stmt = stmt.where(ParentStudentLink.parent_id == current_user.id)
    elif current_user.role == UserRole.STUDENT:
        stmt = stmt.where(ParentStudentLink.student_id == current_user.id)
    else:
        if parent_id is not None:
            stmt = stmt.where(ParentStudentLink.parent_id == parent_id)
        if student_id is not None:
            stmt = stmt.where(ParentStudentLink.student_id == student_id)
    links = list((await db.execute(stmt)).scalars().all())
    return [ParentStudentLinkResponse.model_validate(l) for l in links]


# --- Classes & Enrollment ---


@router.post(
    "/classes",
    response_model=ClassGroupResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_class_group(
    payload: ClassGroupCreate,
    current_user: User = Depends(require_roles(UserRole.DIRECTOR)),
    db: AsyncSession = Depends(get_db),
) -> ClassGroupResponse:
    school_id = payload.school_id or current_user.school_id
    if school_id is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="school_id talab qilinadi.")
    ensure_same_school(current_user, school_id)

    if payload.homeroom_teacher_id is not None:
        teacher = (
            await db.execute(
                select(User).where(
                    User.id == payload.homeroom_teacher_id,
                    User.role == UserRole.TEACHER,
                )
            )
        ).scalar_one_or_none()
        if teacher is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Sinf rahbari (o'qituvchi) topilmadi.",
            )

    class_group = ClassGroup(
        school_id=school_id,
        name=payload.name.strip(),
        grade_level=payload.grade_level,
        academic_year=payload.academic_year,
        homeroom_teacher_id=payload.homeroom_teacher_id,
    )
    db.add(class_group)
    await db.commit()
    await db.refresh(class_group)
    return ClassGroupResponse.model_validate(class_group)


@router.get("/classes", response_model=list[ClassGroupResponse])
async def list_classes(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[ClassGroupResponse]:
    stmt = select(ClassGroup).order_by(ClassGroup.grade_level.asc(), ClassGroup.name.asc())
    if current_user.school_id is not None:
        stmt = stmt.where(ClassGroup.school_id == current_user.school_id)
    classes = list((await db.execute(stmt)).scalars().all())
    return [ClassGroupResponse.model_validate(c) for c in classes]


@router.patch("/classes/{class_id}", response_model=ClassGroupResponse)
async def update_class_group(
    class_id: int,
    payload: ClassGroupUpdate,
    current_user: User = Depends(require_roles(UserRole.DIRECTOR)),
    db: AsyncSession = Depends(get_db),
) -> ClassGroupResponse:
    cg = (await db.execute(select(ClassGroup).where(ClassGroup.id == class_id))).scalar_one_or_none()
    if cg is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sinf topilmadi.")
    ensure_same_school(current_user, cg.school_id)

    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(cg, field, val)
    await db.commit()
    await db.refresh(cg)
    return ClassGroupResponse.model_validate(cg)


@router.post(
    "/classes/{class_id}/enroll",
    response_model=ClassEnrollmentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def enroll_student(
    class_id: int,
    payload: ClassEnrollmentCreate,
    current_user: User = Depends(require_roles(UserRole.DIRECTOR, UserRole.TEACHER)),
    db: AsyncSession = Depends(get_db),
) -> ClassEnrollmentResponse:
    cg = (await db.execute(select(ClassGroup).where(ClassGroup.id == class_id))).scalar_one_or_none()
    if cg is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sinf topilmadi.")
    ensure_same_school(current_user, cg.school_id)

    student = (
        await db.execute(
            select(User).where(User.id == payload.student_id, User.role == UserRole.STUDENT)
        )
    ).scalar_one_or_none()
    if student is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="O'quvchi topilmadi.")

    exists = await db.execute(
        select(ClassEnrollment).where(
            ClassEnrollment.class_id == class_id,
            ClassEnrollment.student_id == payload.student_id,
        )
    )
    if exists.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="O'quvchi ushbu sinfga allaqachon biriktirilgan.",
        )

    enrollment = ClassEnrollment(class_id=class_id, student_id=payload.student_id, is_active=True)
    db.add(enrollment)
    await db.commit()
    await db.refresh(enrollment)
    return ClassEnrollmentResponse.model_validate(enrollment)


@router.get("/classes/{class_id}/students", response_model=list[UserResponse])
async def list_class_students(
    class_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[UserResponse]:
    cg = (await db.execute(select(ClassGroup).where(ClassGroup.id == class_id))).scalar_one_or_none()
    if cg is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sinf topilmadi.")
    ensure_same_school(current_user, cg.school_id)

    res = await db.execute(
        select(User)
        .join(ClassEnrollment, ClassEnrollment.student_id == User.id)
        .where(
            ClassEnrollment.class_id == class_id,
            ClassEnrollment.is_active.is_(True),
        )
        .order_by(User.full_name.asc())
    )
    return [UserResponse.model_validate(u) for u in res.scalars().all()]


# --- Subjects & Assignments ---


@router.post(
    "/subjects",
    response_model=SubjectResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_subject(
    payload: SubjectCreate,
    current_user: User = Depends(require_roles(UserRole.DIRECTOR)),
    db: AsyncSession = Depends(get_db),
) -> SubjectResponse:
    school_id = payload.school_id or current_user.school_id
    if school_id is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="school_id talab qilinadi.")
    ensure_same_school(current_user, school_id)

    subject = Subject(
        school_id=school_id,
        name=payload.name.strip(),
        code=payload.code.strip().upper(),
        description=payload.description,
    )
    db.add(subject)
    await db.commit()
    await db.refresh(subject)
    return SubjectResponse.model_validate(subject)


@router.get("/subjects", response_model=list[SubjectResponse])
async def list_subjects(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[SubjectResponse]:
    stmt = select(Subject).order_by(Subject.name.asc())
    if current_user.school_id is not None:
        stmt = stmt.where(Subject.school_id == current_user.school_id)
    subjects = list((await db.execute(stmt)).scalars().all())
    return [SubjectResponse.model_validate(s) for s in subjects]


@router.post(
    "/subject-assignments",
    response_model=SubjectAssignmentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_subject_assignment(
    payload: SubjectAssignmentCreate,
    current_user: User = Depends(require_roles(UserRole.DIRECTOR)),
    db: AsyncSession = Depends(get_db),
) -> SubjectAssignmentResponse:
    cg = (
        await db.execute(select(ClassGroup).where(ClassGroup.id == payload.class_id))
    ).scalar_one_or_none()
    if cg is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sinf topilmadi.")
    ensure_same_school(current_user, cg.school_id)

    teacher = (
        await db.execute(
            select(User).where(User.id == payload.teacher_id, User.role == UserRole.TEACHER)
        )
    ).scalar_one_or_none()
    if teacher is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="O'qituvchi topilmadi.")

    subject = (
        await db.execute(select(Subject).where(Subject.id == payload.subject_id))
    ).scalar_one_or_none()
    if subject is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Fan topilmadi.")

    assignment = SubjectAssignment(**payload.model_dump())
    db.add(assignment)
    await db.commit()
    await db.refresh(assignment)
    return SubjectAssignmentResponse.model_validate(assignment)


@router.get("/subject-assignments", response_model=list[SubjectAssignmentResponse])
async def list_subject_assignments(
    class_id: int | None = Query(default=None),
    teacher_id: int | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[SubjectAssignmentResponse]:
    stmt = select(SubjectAssignment)
    if class_id is not None:
        stmt = stmt.where(SubjectAssignment.class_id == class_id)
    if teacher_id is not None:
        stmt = stmt.where(SubjectAssignment.teacher_id == teacher_id)
    rows = list((await db.execute(stmt)).scalars().all())
    return [SubjectAssignmentResponse.model_validate(r) for r in rows]
