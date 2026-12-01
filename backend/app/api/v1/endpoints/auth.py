from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.limiter import limiter
from app.core.security import (
    bearer_scheme,
    create_access_token,
    create_refresh_token,
    decode_token,
    get_current_user,
    hash_password,
    is_token_revoked,
    revoke_token,
    verify_password,
)
from app.db.session import get_db
from app.models.enums import UserRole
from app.models.gamification import StarWallet, StudentProgress
from app.models.user_school import ClassEnrollment, ParentStudentLink, School, User
from app.schemas.auth import (
    BootstrapSchoolRequest,
    BootstrapStatusResponse,
    LoginRequest,
    LogoutRequest,
    MeResponse,
    PublicSchoolOption,
    RefreshTokenRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.get("/bootstrap-status", response_model=BootstrapStatusResponse)
async def get_bootstrap_status(
    db: AsyncSession = Depends(get_db),
) -> BootstrapStatusResponse:
    """Check whether initial school + director setup is required and list active schools."""
    schools = list(
        (
            await db.execute(
                select(School).where(School.is_active.is_(True)).order_by(School.id.asc())
            )
        )
        .scalars()
        .all()
    )
    has_director = (
        await db.execute(select(User.id).where(User.role == UserRole.DIRECTOR).limit(1))
    ).scalar_one_or_none() is not None

    return BootstrapStatusResponse(
        needs_bootstrap=(len(schools) == 0 or not has_director),
        schools=[PublicSchoolOption.model_validate(s) for s in schools],
    )


@router.post(
    "/bootstrap",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("10/hour")
async def bootstrap_first_school(
    request: Request,
    payload: BootstrapSchoolRequest,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    """Create the first real school and director account on a clean database."""
    existing_school = (await db.execute(select(School.id).limit(1))).scalar_one_or_none()
    existing_director = (
        await db.execute(select(User.id).where(User.role == UserRole.DIRECTOR).limit(1))
    ).scalar_one_or_none()

    if existing_school is not None and existing_director is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Tizimda maktab va direktor allaqachon yaratilgan. Oddiy kirishdan foydalaning.",
        )

    existing_email = (
        await db.execute(select(User.id).where(User.email == payload.director_email.lower()))
    ).scalar_one_or_none()
    if existing_email is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ushbu elektron pochta allaqachon band.",
        )

    school = School(
        name=payload.school_name.strip(),
        code=payload.school_code.strip().upper(),
        region=payload.region.strip(),
        district=payload.district.strip(),
        address=payload.address.strip(),
        phone=payload.school_phone.strip() if payload.school_phone else None,
        latitude=payload.latitude,
        longitude=payload.longitude,
        geofence_radius_meters=payload.geofence_radius_meters,
        is_active=True,
    )
    db.add(school)
    await db.flush()

    director = User(
        school_id=school.id,
        email=payload.director_email.lower(),
        phone=payload.director_phone.strip() if payload.director_phone else None,
        full_name=payload.director_full_name.strip(),
        hashed_password=hash_password(payload.director_password),
        role=UserRole.DIRECTOR,
        is_active=True,
    )
    db.add(director)
    await db.commit()
    await db.refresh(director)

    access_token, _, _ = create_access_token(director)
    refresh_token, _, _ = create_refresh_token(director)

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in_minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES,
        user=UserResponse.model_validate(director),
    )


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("20/minute")
async def register(
    request: Request,
    payload: RegisterRequest,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    existing = await db.execute(select(User).where(User.email == payload.email.lower()))
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ushbu elektron pochta allaqachon ro'yxatdan o'tgan.",
        )

    if payload.phone:
        phone_exists = await db.execute(select(User).where(User.phone == payload.phone))
        if phone_exists.scalar_one_or_none() is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Ushbu telefon raqami allaqachon ro'yxatdan o'tgan.",
            )

    if payload.school_id is not None:
        school_res = await db.execute(select(School.id).where(School.id == payload.school_id))
        if school_res.scalar_one_or_none() is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Ko'rsatilgan maktab topilmadi.",
            )

    user = User(
        school_id=payload.school_id,
        email=payload.email.lower(),
        phone=payload.phone,
        full_name=payload.full_name.strip(),
        hashed_password=hash_password(payload.password),
        role=payload.role,
        is_active=True,
    )
    db.add(user)
    await db.flush()

    if user.role == UserRole.STUDENT:
        db.add(StarWallet(student_id=user.id))
        db.add(StudentProgress(student_id=user.id))

    await db.commit()
    await db.refresh(user)

    access_token, _, _ = create_access_token(user)
    refresh_token, _, _ = create_refresh_token(user)

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in_minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES,
        user=UserResponse.model_validate(user),
    )


@router.post("/login", response_model=TokenResponse)
@limiter.limit("30/minute")
async def login(
    request: Request,
    payload: LoginRequest,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    result = await db.execute(select(User).where(User.email == payload.email.lower()))
    user = result.scalar_one_or_none()
    if user is None or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email yoki parol noto'g'ri.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Foydalanuvchi hisobi faol emas.",
        )

    access_token, _, _ = create_access_token(user)
    refresh_token, _, _ = create_refresh_token(user)

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in_minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES,
        user=UserResponse.model_validate(user),
    )


@router.post("/refresh", response_model=TokenResponse)
@limiter.limit("30/minute")
async def refresh_tokens(
    request: Request,
    payload: RefreshTokenRequest,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    decoded = decode_token(payload.refresh_token, expected_type="refresh")
    jti = str(decoded["jti"])
    if await is_token_revoked(db, jti):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token allaqachon ishlatilgan yoki bekor qilingan.",
        )

    user_id = int(decoded["sub"])
    user_res = await db.execute(select(User).where(User.id == user_id))
    user = user_res.scalar_one_or_none()
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Foydalanuvchi topilmadi yoki faol emas.",
        )

    # Rotate refresh token by revoking the previous one
    exp_dt = datetime.fromtimestamp(int(decoded["exp"]), tz=timezone.utc)
    await revoke_token(db, jti=jti, user_id=user.id, token_type="refresh", expires_at=exp_dt)
    await db.commit()

    access_token, _, _ = create_access_token(user)
    new_refresh_token, _, _ = create_refresh_token(user)

    return TokenResponse(
        access_token=access_token,
        refresh_token=new_refresh_token,
        expires_in_minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES,
        user=UserResponse.model_validate(user),
    )


@router.post("/logout", status_code=status.HTTP_200_OK)
async def logout(
    payload: LogoutRequest | None = None,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    if credentials is not None:
        access_payload = decode_token(credentials.credentials, expected_type="access")
        await revoke_token(
            db,
            jti=str(access_payload["jti"]),
            user_id=current_user.id,
            token_type="access",
            expires_at=datetime.fromtimestamp(int(access_payload["exp"]), tz=timezone.utc),
        )

    if payload and payload.refresh_token:
        refresh_payload = decode_token(payload.refresh_token, expected_type="refresh")
        if int(refresh_payload["sub"]) == current_user.id:
            await revoke_token(
                db,
                jti=str(refresh_payload["jti"]),
                user_id=current_user.id,
                token_type="refresh",
                expires_at=datetime.fromtimestamp(int(refresh_payload["exp"]), tz=timezone.utc),
            )

    await db.commit()
    return {"detail": "Tizimdan muvaffaqiyatli chiqildi."}


@router.get("/me", response_model=MeResponse)
async def get_me(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MeResponse:
    school_name: str | None = None
    if current_user.school_id is not None:
        s_res = await db.execute(select(School.name).where(School.id == current_user.school_id))
        school_name = s_res.scalar_one_or_none()

    enrolled_class_ids: list[int] = []
    linked_student_ids: list[int] = []

    if current_user.role == UserRole.STUDENT:
        enr_res = await db.execute(
            select(ClassEnrollment.class_id).where(
                ClassEnrollment.student_id == current_user.id,
                ClassEnrollment.is_active.is_(True),
            )
        )
        enrolled_class_ids = list(enr_res.scalars().all())
    elif current_user.role == UserRole.PARENT:
        link_res = await db.execute(
            select(ParentStudentLink.student_id).where(
                ParentStudentLink.parent_id == current_user.id
            )
        )
        linked_student_ids = list(link_res.scalars().all())

    return MeResponse(
        **UserResponse.model_validate(current_user).model_dump(),
        school_name=school_name,
        enrolled_class_ids=enrolled_class_ids,
        linked_student_ids=linked_student_ids,
    )
