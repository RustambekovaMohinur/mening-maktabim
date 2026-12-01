from __future__ import annotations

import hashlib
import hmac
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from passlib.context import CryptContext
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.session import get_db
from app.models.enums import UserRole
from app.models.user_school import ParentStudentLink, RevokedToken, User

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
bearer_scheme = HTTPBearer(auto_error=False)


def hash_password(plain_password: str) -> str:
    """Hash a plaintext password using bcrypt via passlib."""
    return pwd_context.hash(plain_password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against a stored bcrypt hash."""
    try:
        return pwd_context.verify(plain_password, hashed_password)
    except Exception:
        return False


def _create_token(
    subject: str,
    token_type: str,
    expires_delta: timedelta,
    extra_claims: dict[str, Any] | None = None,
) -> tuple[str, str, datetime]:
    now = datetime.now(timezone.utc)
    expire_at = now + expires_delta
    jti = str(uuid.uuid4())
    payload: dict[str, Any] = {
        "sub": subject,
        "type": token_type,
        "jti": jti,
        "iat": int(now.timestamp()),
        "exp": int(expire_at.timestamp()),
    }
    if extra_claims:
        payload.update(extra_claims)
    encoded = jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)
    return encoded, jti, expire_at


def create_access_token(user: User) -> tuple[str, str, datetime]:
    return _create_token(
        subject=str(user.id),
        token_type="access",
        expires_delta=timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
        extra_claims={
            "role": user.role.value,
            "school_id": user.school_id,
            "email": user.email,
        },
    )


def create_refresh_token(user: User) -> tuple[str, str, datetime]:
    return _create_token(
        subject=str(user.id),
        token_type="refresh",
        expires_delta=timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
        extra_claims={
            "role": user.role.value,
            "school_id": user.school_id,
        },
    )


def decode_token(token: str, expected_type: str | None = None) -> dict[str, Any]:
    try:
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM],
        )
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token muddati tugagan (Token expired).",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Noto'g'ri token (Invalid authentication token).",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    if expected_type and payload.get("type") != expected_type:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Noto'g'ri token turi. Kutilgan: {expected_type}.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not payload.get("sub") or not payload.get("jti"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token ma'lumotlari to'liq emas.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return payload


async def is_token_revoked(db: AsyncSession, jti: str) -> bool:
    result = await db.execute(select(RevokedToken.id).where(RevokedToken.jti == jti))
    return result.scalar_one_or_none() is not None


async def revoke_token(
    db: AsyncSession,
    jti: str,
    user_id: int,
    token_type: str,
    expires_at: datetime,
) -> None:
    existing = await db.execute(select(RevokedToken.id).where(RevokedToken.jti == jti))
    if existing.scalar_one_or_none() is None:
        db.add(
            RevokedToken(
                jti=jti,
                user_id=user_id,
                token_type=token_type,
                expires_at=expires_at,
            )
        )
        await db.flush()


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Avtorizatsiya talab qilinadi (Missing Bearer token).",
            headers={"WWW-Authenticate": "Bearer"},
        )

    payload = decode_token(credentials.credentials, expected_type="access")
    jti = str(payload["jti"])
    if await is_token_revoked(db, jti):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token bekor qilingan (Token has been revoked).",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        user_id = int(payload["sub"])
    except (ValueError, TypeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token subyekti noto'g'ri.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Foydalanuvchi topilmadi.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Foydalanuvchi hisobi faolsizlantirilgan.",
        )
    return user


def require_roles(*roles: UserRole | str) -> Callable[..., Any]:
    """FastAPI dependency enforcing that current_user holds one of the permitted roles."""
    allowed_roles = {
        r if isinstance(r, UserRole) else UserRole(r)
        for r in roles
    }

    async def role_checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed_roles:
            allowed_str = ", ".join(sorted(r.value for r in allowed_roles))
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Ruxsat yo'q. Talab qilingan rol(lar): {allowed_str}.",
            )
        return current_user

    return role_checker


async def is_parent_of_student(
    db: AsyncSession,
    parent_id: int,
    student_id: int,
) -> bool:
    result = await db.execute(
        select(ParentStudentLink.id).where(
            ParentStudentLink.parent_id == parent_id,
            ParentStudentLink.student_id == student_id,
        )
    )
    return result.scalar_one_or_none() is not None


async def ensure_student_access(
    db: AsyncSession,
    current_user: User,
    student_id: int,
    allow_teachers: bool = True,
) -> User:
    """Verify that current_user is authorized to view or act for student_id and return the student."""
    result = await db.execute(
        select(User).where(User.id == student_id, User.role == UserRole.STUDENT)
    )
    student = result.scalar_one_or_none()
    if student is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="O'quvchi topilmadi.",
        )

    if current_user.role == UserRole.DIRECTOR:
        if current_user.school_id and student.school_id and current_user.school_id != student.school_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Boshqa maktab o'quvchisiga ruxsat yo'q.",
            )
        return student

    if current_user.role == UserRole.TEACHER:
        if not allow_teachers:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Ushbu amal uchun o'qituvchi ruxsati yetarli emas.",
            )
        if current_user.school_id != student.school_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Boshqa maktab o'quvchisiga ruxsat yo'q.",
            )
        return student

    if current_user.role == UserRole.STUDENT:
        if current_user.id != student_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Faqat o'zingizga tegishli ma'lumotlarga ruxsat bor.",
            )
        return student

    if current_user.role == UserRole.PARENT:
        linked = await is_parent_of_student(db, current_user.id, student_id)
        if not linked:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Ushbu o'quvchi sizning farzandingiz sifatida bog'lanmagan.",
            )
        return student

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Ruxsat berilmadi.",
    )


def ensure_same_school(current_user: User, school_id: int) -> None:
    if current_user.school_id is not None and current_user.school_id != school_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Boshqa maktab ma'lumotlariga kirish taqiqlangan.",
        )


def generate_anonymous_sender_reference(user_id: int) -> tuple[str, str]:
    """Create a cryptographically non-reversible salted hash and masked sender reference.

    Because a fresh 16-byte cryptographic salt is mixed into every submission, neither
    teachers, parents, students, nor the director can reverse the hash back to user_id
    or correlate two submissions from the same student.
    """
    random_salt = secrets.token_hex(16)
    message = f"{user_id}:{random_salt}".encode("utf-8")
    digest = hmac.new(
        settings.SECRET_KEY.encode("utf-8"),
        message,
        hashlib.sha256,
    ).hexdigest()
    masked_ref = f"MAXFIY-{digest[:8].upper()}"
    return digest, masked_ref
