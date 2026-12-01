from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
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
from app.models.enums import NotificationPriority, NotificationType, SOSStatus, UserRole
from app.models.safety import AttendanceLog, SOSAlert
from app.models.user_school import ParentStudentLink, User
from app.schemas.safety import (
    AttendanceLogResponse,
    FreeTimeRadarResponse,
    GPSCheckInRequest,
    SOSAlertResponse,
    SOSCreateRequest,
    SOSResolveRequest,
)
from app.services.attendance_service import evaluate_free_time_radar, perform_gps_check_in
from app.services.notification_service import (
    bulk_create_notifications,
    get_linked_parent_ids,
    get_school_director_ids,
    get_student_homeroom_teacher_id,
)

router = APIRouter(prefix="/safety", tags=["Safety, GPS Attendance, Radar & SOS"])


@router.post(
    "/check-in",
    response_model=AttendanceLogResponse,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("30/minute")
async def gps_check_in(
    request: Request,
    payload: GPSCheckInRequest,
    current_user: User = Depends(require_roles(UserRole.STUDENT)),
    db: AsyncSession = Depends(get_db),
) -> AttendanceLogResponse:
    """'Men Keldim' GPS geofence check-in using real Haversine distance."""
    log, geofence_radius, parents_notified = await perform_gps_check_in(
        db,
        student=current_user,
        latitude=payload.latitude,
        longitude=payload.longitude,
        accuracy_meters=payload.accuracy_meters,
        note=payload.note,
    )
    await db.commit()
    await db.refresh(log)

    return AttendanceLogResponse(
        **AttendanceLogResponse.model_validate(log).model_dump(
            exclude={"geofence_radius_meters", "parents_notified_count"}
        ),
        geofence_radius_meters=geofence_radius,
        parents_notified_count=parents_notified,
    )


@router.get("/attendance/{student_id}", response_model=list[AttendanceLogResponse])
async def get_student_attendance_logs(
    student_id: int,
    limit: int = Query(default=30, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[AttendanceLogResponse]:
    await ensure_student_access(db, current_user, student_id)
    logs = list(
        (
            await db.execute(
                select(AttendanceLog)
                .where(AttendanceLog.student_id == student_id)
                .order_by(AttendanceLog.check_in_time.desc())
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )
    return [AttendanceLogResponse.model_validate(l) for l in logs]


@router.get("/radar/{student_id}", response_model=FreeTimeRadarResponse)
async def get_free_time_radar(
    student_id: int,
    at_timestamp: datetime | None = Query(
        default=None,
        description="Optional ISO-8601 timestamp to evaluate radar at a specific time",
    ),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> FreeTimeRadarResponse:
    """'Bo'sh vaqt radari' — correlates live timetable against student GPS check-in status."""
    student = await ensure_student_access(db, current_user, student_id)
    return await evaluate_free_time_radar(db, student=student, evaluate_at=at_timestamp)


@router.post(
    "/sos",
    response_model=SOSAlertResponse,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("10/minute")
async def trigger_sos_alert(
    request: Request,
    payload: SOSCreateRequest,
    current_user: User = Depends(require_roles(UserRole.STUDENT)),
    db: AsyncSession = Depends(get_db),
) -> SOSAlertResponse:
    """'SOS tugmasi' — immediate critical emergency alert to linked parents, class teacher, and director."""
    if current_user.school_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="O'quvchi maktabga biriktirilmagan.",
        )

    alert = SOSAlert(
        school_id=current_user.school_id,
        student_id=current_user.id,
        latitude=payload.latitude,
        longitude=payload.longitude,
        message=payload.message,
        status=SOSStatus.ACTIVE,
    )
    db.add(alert)
    await db.flush()

    recipients: set[int] = set()
    recipients.update(await get_linked_parent_ids(db, current_user.id))
    recipients.update(await get_school_director_ids(db, current_user.school_id))
    homeroom_tid = await get_student_homeroom_teacher_id(db, current_user.id)
    if homeroom_tid is not None:
        recipients.add(homeroom_tid)

    coords_text = (
        f"GPS: ({payload.latitude:.6f}, {payload.longitude:.6f})."
        if payload.latitude is not None and payload.longitude is not None
        else "GPS koordinatalari ilova tomonidan yuborilmagan."
    )

    notifs = await bulk_create_notifications(
        db,
        recipient_ids=recipients,
        sender_id=current_user.id,
        school_id=current_user.school_id,
        notification_type=NotificationType.SOS_EMERGENCY,
        priority=NotificationPriority.CRITICAL,
        title=f"SHOSHILINCH SOS: {current_user.full_name}!",
        message=(
            f"O'quvchi {current_user.full_name} SOS tugmasini bosdi! "
            f"Xabar: {payload.message or 'Shoshilinch yordam kerak'}. {coords_text}"
        ),
        metadata_json={
            "sos_alert_id": alert.id,
            "student_id": current_user.id,
            "latitude": payload.latitude,
            "longitude": payload.longitude,
        },
    )

    await db.commit()
    await db.refresh(alert)

    return SOSAlertResponse(
        **SOSAlertResponse.model_validate(alert).model_dump(exclude={"notified_recipients_count"}),
        notified_recipients_count=len(notifs),
    )


@router.get("/sos", response_model=list[SOSAlertResponse])
async def list_sos_alerts(
    status_filter: SOSStatus | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[SOSAlertResponse]:
    stmt = select(SOSAlert).order_by(SOSAlert.created_at.desc())
    if current_user.role == UserRole.STUDENT:
        stmt = stmt.where(SOSAlert.student_id == current_user.id)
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
        stmt = stmt.where(SOSAlert.student_id.in_(child_ids or [-1]))
    else:
        if current_user.school_id is not None:
            stmt = stmt.where(SOSAlert.school_id == current_user.school_id)

    if status_filter is not None:
        stmt = stmt.where(SOSAlert.status == status_filter)

    alerts = list((await db.execute(stmt)).scalars().all())
    return [SOSAlertResponse.model_validate(a) for a in alerts]


@router.patch("/sos/{alert_id}/resolve", response_model=SOSAlertResponse)
async def resolve_sos_alert(
    alert_id: int,
    payload: SOSResolveRequest,
    current_user: User = Depends(
        require_roles(UserRole.DIRECTOR, UserRole.TEACHER, UserRole.PARENT)
    ),
    db: AsyncSession = Depends(get_db),
) -> SOSAlertResponse:
    alert = (await db.execute(select(SOSAlert).where(SOSAlert.id == alert_id))).scalar_one_or_none()
    if alert is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="SOS signali topilmadi.")

    if current_user.role == UserRole.PARENT:
        await ensure_student_access(db, current_user, alert.student_id, allow_teachers=False)
    else:
        ensure_same_school(current_user, alert.school_id)

    alert.status = payload.status
    alert.acknowledged_by_id = current_user.id
    alert.acknowledged_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(alert)
    return SOSAlertResponse.model_validate(alert)
