from datetime import date, datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.limiter import limiter
from app.core.security import (
    ensure_same_school,
    generate_anonymous_sender_reference,
    require_roles,
)
from app.db.session import get_db
from app.models.enums import (
    NotificationPriority,
    NotificationType,
    SecretReportStatus,
    UserRole,
)
from app.models.management import SecretReport
from app.models.user_school import User
from app.schemas.management import (
    OneClickReportResponse,
    SecretReportCreateRequest,
    SecretReportDirectorResponse,
    SecretReportSubmitAck,
    SecretReportUpdateRequest,
)
from app.services.notification_service import bulk_create_notifications, get_school_director_ids
from app.services.report_service import build_one_click_report, render_one_click_report_csv

router = APIRouter(prefix="/management", tags=["Management, Secret Reports & 1-Click Reports"])


# --- Maxfiy Ariza (Secret Application) ---


@router.post(
    "/secret-reports",
    response_model=SecretReportSubmitAck,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("10/hour")
async def submit_secret_report(
    request: Request,
    payload: SecretReportCreateRequest,
    current_user: User = Depends(require_roles(UserRole.STUDENT)),
    db: AsyncSession = Depends(get_db),
) -> SecretReportSubmitAck:
    """Student submits a strictly confidential report with non-reversible masked sender identity."""
    if current_user.school_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="O'quvchi maktabga biriktirilmagan.",
        )

    sender_hash, masked_ref = generate_anonymous_sender_reference(current_user.id)
    report = SecretReport(
        school_id=current_user.school_id,
        sender_token_hash=sender_hash,
        masked_sender_ref=masked_ref,
        category=payload.category,
        subject_title=payload.subject_title.strip(),
        content=payload.content.strip(),
        status=SecretReportStatus.NEW,
    )
    db.add(report)
    await db.flush()

    director_ids = await get_school_director_ids(db, current_user.school_id)
    if director_ids:
        await bulk_create_notifications(
            db,
            recipient_ids=director_ids,
            sender_id=None,  # Strictly anonymous — never expose student user_id
            school_id=current_user.school_id,
            notification_type=NotificationType.SECRET_REPORT,
            priority=NotificationPriority.HIGH,
            title=f"Yangi 'Maxfiy Ariza' ({masked_ref})",
            message=(
                f"Toifa: {payload.category.value}. Mavzu: {payload.subject_title.strip()}. "
                f"Batafsil ko'rish uchun direktor paneliga kiring."
            ),
            metadata_json={"secret_report_id": report.id, "masked_sender_ref": masked_ref},
        )

    await db.commit()
    await db.refresh(report)

    return SecretReportSubmitAck(
        id=report.id,
        masked_sender_ref=report.masked_sender_ref,
        category=report.category,
        status=report.status,
        created_at=report.created_at,
    )


@router.get("/secret-reports", response_model=list[SecretReportDirectorResponse])
async def list_secret_reports(
    status_filter: SecretReportStatus | None = Query(default=None),
    current_user: User = Depends(require_roles(UserRole.DIRECTOR)),
    db: AsyncSession = Depends(get_db),
) -> list[SecretReportDirectorResponse]:
    """Director-only endpoint to inspect confidential school reports."""
    stmt = select(SecretReport).order_by(SecretReport.created_at.desc())
    if current_user.school_id is not None:
        stmt = stmt.where(SecretReport.school_id == current_user.school_id)
    if status_filter is not None:
        stmt = stmt.where(SecretReport.status == status_filter)

    reports = list((await db.execute(stmt)).scalars().all())
    return [SecretReportDirectorResponse.model_validate(r) for r in reports]


@router.patch("/secret-reports/{report_id}", response_model=SecretReportDirectorResponse)
async def update_secret_report(
    report_id: int,
    payload: SecretReportUpdateRequest,
    current_user: User = Depends(require_roles(UserRole.DIRECTOR)),
    db: AsyncSession = Depends(get_db),
) -> SecretReportDirectorResponse:
    """Director-only endpoint to update confidential report review status and action notes."""
    report = (
        await db.execute(select(SecretReport).where(SecretReport.id == report_id))
    ).scalar_one_or_none()
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Maxfiy ariza topilmadi.")
    ensure_same_school(current_user, report.school_id)

    report.status = payload.status
    if payload.director_response is not None:
        report.director_response = payload.director_response
    report.reviewed_by_id = current_user.id
    report.reviewed_at = datetime.now(timezone.utc)

    await db.commit()
    await db.refresh(report)
    return SecretReportDirectorResponse.model_validate(report)


# --- 1-Click School / Class Analytics Reports ---


@router.get(
    "/reports/one-click",
    response_model=OneClickReportResponse,
)
async def get_one_click_report(
    class_id: int | None = Query(default=None),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    format: Literal["json", "csv"] = Query(default="json"),
    current_user: User = Depends(require_roles(UserRole.DIRECTOR, UserRole.TEACHER)),
    db: AsyncSession = Depends(get_db),
) -> OneClickReportResponse | Response:
    if current_user.school_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Foydalanuvchi maktabga biriktirilmagan.",
        )
    if date_from and date_to and date_from > date_to:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="date_from date_to dan katta bo'lmasligi kerak.",
        )

    report = await build_one_click_report(
        db,
        school_id=current_user.school_id,
        class_id=class_id,
        date_from=date_from,
        date_to=date_to,
    )

    if format == "csv":
        csv_content = render_one_click_report_csv(report)
        scope_tag = f"class_{class_id}" if class_id else f"school_{current_user.school_id}"
        filename = f"mening_maktabim_report_{scope_tag}.csv"
        return Response(
            content=csv_content.encode("utf-8"),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    return report
