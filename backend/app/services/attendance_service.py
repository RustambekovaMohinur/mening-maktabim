from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.academic import TimetableSlot
from app.models.enums import AttendanceStatus, NotificationPriority, NotificationType
from app.models.safety import AttendanceLog
from app.models.user_school import ClassGroup, School, Subject, User
from app.schemas.safety import FreeTimeRadarResponse, RadarSlotSummary
from app.services.notification_service import (
    bulk_create_notifications,
    get_linked_parent_ids,
    get_student_active_class_id,
)

EARTH_RADIUS_METERS = 6_371_000.0


def get_school_timezone() -> timezone | ZoneInfo:
    try:
        return ZoneInfo(settings.SCHOOL_TIMEZONE)
    except (ZoneInfoNotFoundError, KeyError):
        # Safe fallback for Windows environments without tzdata installed (Asia/Tashkent = UTC+5)
        return timezone(timedelta(hours=5))


def get_school_local_now() -> datetime:
    return datetime.now(timezone.utc).astimezone(get_school_timezone())


def haversine_distance_meters(
    lat1: float,
    lon1: float,
    lat2: float,
    lon2: float,
) -> float:
    """Compute exact great-circle distance in meters using the Haversine formula."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(delta_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))
    return round(EARTH_RADIUS_METERS * c, 2)


async def perform_gps_check_in(
    db: AsyncSession,
    *,
    student: User,
    latitude: float,
    longitude: float,
    accuracy_meters: float | None = None,
    note: str | None = None,
) -> tuple[AttendanceLog, float, int]:
    if student.school_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="O'quvchi biror maktabga biriktirilmagan.",
        )

    school_res = await db.execute(select(School).where(School.id == student.school_id))
    school = school_res.scalar_one_or_none()
    if school is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Maktab topilmadi.")

    distance_m = haversine_distance_meters(
        latitude, longitude, school.latitude, school.longitude
    )
    is_within = distance_m <= school.geofence_radius_meters
    attendance_status = (
        AttendanceStatus.PRESENT if is_within else AttendanceStatus.OUTSIDE_GEOFENCE
    )

    local_now = get_school_local_now()
    class_id = await get_student_active_class_id(db, student.id)

    log = AttendanceLog(
        school_id=school.id,
        student_id=student.id,
        class_id=class_id,
        attendance_date=local_now.date(),
        check_in_time=datetime.now(timezone.utc),
        latitude=latitude,
        longitude=longitude,
        accuracy_meters=accuracy_meters,
        distance_meters=distance_m,
        status=attendance_status,
        source="gps_checkin",
        note=note,
        recorded_by_id=student.id,
    )
    db.add(log)
    await db.flush()

    if is_within:
        # Import lazily to avoid circular import between attendance_service and gamification_service
        from app.services.gamification_service import record_student_activity

        await record_student_activity(
            db,
            student_id=student.id,
            xp_delta=10,
            activity_date=local_now.date(),
        )

    parent_ids = await get_linked_parent_ids(db, student.id)
    notified_count = 0
    if parent_ids:
        if is_within:
            title = f"Men Keldim: {student.full_name} maktabga yetib keldi"
            msg = (
                f"{student.full_name} soat {local_now.strftime('%H:%M')} da "
                f"{school.name} hududida ({distance_m:.1f} m) ro'yxatdan o'tdi."
            )
            prio = NotificationPriority.NORMAL
        else:
            title = f"Ogohlantirish: {student.full_name} maktab hududidan tashqarida!"
            msg = (
                f"{student.full_name} soat {local_now.strftime('%H:%M')} da check-in qildi, "
                f"lekin maktabdan {distance_m:.1f} m uzoqlikda (ruxsat etilgan radius: "
                f"{school.geofence_radius_meters:.0f} m)."
            )
            prio = NotificationPriority.HIGH

        notifs = await bulk_create_notifications(
            db,
            recipient_ids=parent_ids,
            sender_id=student.id,
            school_id=school.id,
            notification_type=NotificationType.ATTENDANCE,
            priority=prio,
            title=title,
            message=msg,
            metadata_json={
                "attendance_log_id": log.id,
                "student_id": student.id,
                "status": attendance_status.value,
                "distance_meters": distance_m,
                "latitude": latitude,
                "longitude": longitude,
            },
        )
        notified_count = len(notifs)

    return log, school.geofence_radius_meters, notified_count


async def evaluate_free_time_radar(
    db: AsyncSession,
    *,
    student: User,
    evaluate_at: datetime | None = None,
) -> FreeTimeRadarResponse:
    local_now = (
        evaluate_at.astimezone(get_school_timezone())
        if evaluate_at is not None
        else get_school_local_now()
    )
    day_of_week = local_now.isoweekday()  # 1=Mon .. 7=Sun
    current_t = local_now.time().replace(tzinfo=None)

    class_id = await get_student_active_class_id(db, student.id)
    class_name: str | None = None
    slots: list[tuple[TimetableSlot, str, str]] = []

    if class_id is not None:
        cg_res = await db.execute(select(ClassGroup).where(ClassGroup.id == class_id))
        cg = cg_res.scalar_one_or_none()
        if cg is not None:
            class_name = cg.name

        if day_of_week <= 6:
            slots_res = await db.execute(
                select(TimetableSlot, Subject.name, User.full_name)
                .join(Subject, Subject.id == TimetableSlot.subject_id)
                .join(User, User.id == TimetableSlot.teacher_id)
                .where(
                    TimetableSlot.class_id == class_id,
                    TimetableSlot.day_of_week == day_of_week,
                    TimetableSlot.is_active.is_(True),
                )
                .order_by(TimetableSlot.start_time.asc())
            )
            slots = list(slots_res.all())

    current_slot: RadarSlotSummary | None = None
    next_slot: RadarSlotSummary | None = None

    if day_of_week == 7:
        schedule_state = "weekend"
    elif not slots:
        schedule_state = "no_schedule"
    else:
        first_start = slots[0][0].start_time
        last_end = slots[-1][0].end_time

        for slot, subj_name, teacher_name in slots:
            summary = RadarSlotSummary(
                slot_id=slot.id,
                period_number=slot.period_number,
                subject_name=subj_name,
                teacher_name=teacher_name,
                room=slot.room,
                start_time=slot.start_time,
                end_time=slot.end_time,
            )
            if slot.start_time <= current_t <= slot.end_time:
                current_slot = summary
            elif slot.start_time > current_t and next_slot is None:
                next_slot = summary

        if current_slot is not None:
            schedule_state = "in_lesson"
        elif current_t < first_start:
            schedule_state = "before_school"
        elif current_t > last_end:
            schedule_state = "after_school"
        else:
            schedule_state = "break_gap"

    # Latest attendance log for today
    latest_log_res = await db.execute(
        select(AttendanceLog)
        .where(
            AttendanceLog.student_id == student.id,
            AttendanceLog.attendance_date == local_now.date(),
        )
        .order_by(AttendanceLog.check_in_time.desc())
        .limit(1)
    )
    latest_log = latest_log_res.scalar_one_or_none()
    latest_status = latest_log.status if latest_log else None

    # Determine safety status & human-readable advisory
    if latest_status == AttendanceStatus.EXCUSED:
        safety_status = "excused"
        advisory = "O'quvchi bugun rasmiy onlayn spravka asosida uzrli sabab bilan darsdan ozod qilingan."
    elif latest_status == AttendanceStatus.OUTSIDE_GEOFENCE:
        safety_status = "outside_geofence_alert"
        advisory = (
            f"Diqqat! O'quvchining oxirgi GPS check-ini maktab hududidan tashqarida "
            f"({latest_log.distance_meters:.1f} m) qayd etilgan."
            if latest_log and latest_log.distance_meters is not None
            else "Diqqat! O'quvchi maktab hududidan tashqarida qayd etilgan."
        )
    elif schedule_state == "in_lesson":
        if latest_status in {AttendanceStatus.PRESENT, AttendanceStatus.LATE}:
            safety_status = "safe_on_campus"
            advisory = (
                f"O'quvchi hozir maktabda: {current_slot.subject_name} darsida "
                f"({current_slot.room}-xona)."
                if current_slot
                else "O'quvchi hozir darsda."
            )
        else:
            safety_status = "expected_in_school_missing"
            advisory = (
                f"Ogohlantirish! Hozir {current_slot.subject_name} darsi ketmoqda, "
                f"ammo o'quvchi bugun 'Men Keldim' GPS check-in qilmagan."
                if current_slot
                else "Hozir dars vaqti, ammo o'quvchi check-in qilmagan."
            )
    elif schedule_state == "break_gap":
        if latest_status in {AttendanceStatus.PRESENT, AttendanceStatus.LATE}:
            safety_status = "on_campus_free_time"
            advisory = (
                f"O'quvchi maktab hududida tanaffus/bo'sh vaqtda ('oyna'). "
                f"Keyingi dars: {next_slot.subject_name} ({next_slot.start_time.strftime('%H:%M')})."
                if next_slot
                else "O'quvchi maktab hududida tanaffusda."
            )
        else:
            safety_status = "expected_in_school_missing"
            advisory = "Maktabda darslar oralig'idagi tanaffus vaqti, ammo o'quvchining kelganligi qayd etilmagan."
    elif schedule_state in {"after_school", "weekend", "before_school"}:
        safety_status = "after_hours"
        if schedule_state == "before_school" and next_slot:
            advisory = f"Darslar hali boshlanmagan. Birinchi dars: {next_slot.subject_name} ({next_slot.start_time.strftime('%H:%M')})."
        elif schedule_state == "after_school":
            advisory = "Bugungi darslar yakunlangan (maktabdan keyingi bo'sh vaqt)."
        else:
            advisory = "Bugun dam olish kuni (yakshanba)."
    else:
        safety_status = "safe_on_campus" if latest_status == AttendanceStatus.PRESENT else "after_hours"
        advisory = "Bugun uchun dars jadvali topilmadi."

    return FreeTimeRadarResponse(
        student_id=student.id,
        student_name=student.full_name,
        class_id=class_id,
        class_name=class_name,
        evaluated_at=local_now,
        school_timezone=settings.SCHOOL_TIMEZONE,
        day_of_week=day_of_week,
        schedule_state=schedule_state,
        current_slot=current_slot,
        next_slot=next_slot,
        latest_attendance_status=latest_status,
        last_check_in_time=latest_log.check_in_time if latest_log else None,
        last_latitude=latest_log.latitude if latest_log else None,
        last_longitude=latest_log.longitude if latest_log else None,
        last_distance_meters=latest_log.distance_meters if latest_log else None,
        safety_status=safety_status,
        advisory_message=advisory,
    )
