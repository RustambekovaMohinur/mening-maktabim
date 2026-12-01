from __future__ import annotations

from typing import Iterable

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.enums import NotificationPriority, NotificationType, UserRole
from app.models.management import Notification
from app.models.user_school import ClassEnrollment, ClassGroup, ParentStudentLink, User


async def create_notification(
    db: AsyncSession,
    *,
    recipient_id: int,
    title: str,
    message: str,
    notification_type: NotificationType = NotificationType.SYSTEM,
    priority: NotificationPriority = NotificationPriority.NORMAL,
    school_id: int | None = None,
    sender_id: int | None = None,
    metadata_json: dict | None = None,
) -> Notification:
    notification = Notification(
        school_id=school_id,
        recipient_id=recipient_id,
        sender_id=sender_id,
        notification_type=notification_type,
        priority=priority,
        title=title,
        message=message,
        metadata_json=metadata_json,
    )
    db.add(notification)
    await db.flush()
    return notification


async def bulk_create_notifications(
    db: AsyncSession,
    *,
    recipient_ids: Iterable[int],
    title: str,
    message: str,
    notification_type: NotificationType = NotificationType.SYSTEM,
    priority: NotificationPriority = NotificationPriority.NORMAL,
    school_id: int | None = None,
    sender_id: int | None = None,
    metadata_json: dict | None = None,
) -> list[Notification]:
    unique_ids = sorted({int(uid) for uid in recipient_ids if uid is not None})
    created: list[Notification] = []
    for recipient_id in unique_ids:
        notif = Notification(
            school_id=school_id,
            recipient_id=recipient_id,
            sender_id=sender_id,
            notification_type=notification_type,
            priority=priority,
            title=title,
            message=message,
            metadata_json=metadata_json,
        )
        db.add(notif)
        created.append(notif)
    if created:
        await db.flush()
    return created


async def get_linked_parent_ids(db: AsyncSession, student_id: int) -> list[int]:
    result = await db.execute(
        select(ParentStudentLink.parent_id).where(ParentStudentLink.student_id == student_id)
    )
    return list(result.scalars().all())


async def get_school_director_ids(db: AsyncSession, school_id: int) -> list[int]:
    result = await db.execute(
        select(User.id).where(
            User.school_id == school_id,
            User.role == UserRole.DIRECTOR,
            User.is_active.is_(True),
        )
    )
    return list(result.scalars().all())


async def get_student_active_class_id(db: AsyncSession, student_id: int) -> int | None:
    result = await db.execute(
        select(ClassEnrollment.class_id)
        .where(
            ClassEnrollment.student_id == student_id,
            ClassEnrollment.is_active.is_(True),
        )
        .order_by(ClassEnrollment.enrolled_at.desc())
        .limit(1)
    )
    return result.scalar_one_or_none()


async def get_student_homeroom_teacher_id(db: AsyncSession, student_id: int) -> int | None:
    class_id = await get_student_active_class_id(db, student_id)
    if class_id is None:
        return None
    result = await db.execute(
        select(ClassGroup.homeroom_teacher_id).where(ClassGroup.id == class_id)
    )
    return result.scalar_one_or_none()


async def get_class_student_ids(db: AsyncSession, class_id: int) -> list[int]:
    result = await db.execute(
        select(ClassEnrollment.student_id).where(
            ClassEnrollment.class_id == class_id,
            ClassEnrollment.is_active.is_(True),
        )
    )
    return list(result.scalars().all())
