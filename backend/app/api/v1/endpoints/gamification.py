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
from app.models.academic import Grade
from app.models.enums import NotificationPriority, NotificationType, UserRole
from app.models.gamification import StarTransaction
from app.models.user_school import ClassGroup, User
from app.schemas.academic import GradeResponse
from app.schemas.gamification import (
    BuyGradeBoostRequest,
    ClassLeaderboardResponse,
    ShopPurchaseResponse,
    StarAwardRequest,
    StarPenaltyRequest,
    StarTransactionResponse,
    StarWalletResponse,
    StudentProgressResponse,
)
from app.services.gamification_service import (
    award_stars,
    buy_grade_boost,
    compute_weekly_leaderboard,
    get_or_create_progress,
    get_or_create_wallet,
    penalize_stars,
    record_student_activity,
)
from app.services.notification_service import bulk_create_notifications, get_linked_parent_ids

router = APIRouter(prefix="/gamification", tags=["Gamification & Stars"])


@router.post("/grades/{grade_id}/reveal", response_model=GradeResponse)
async def reveal_mystery_grade(
    grade_id: int,
    current_user: User = Depends(require_roles(UserRole.STUDENT)),
    db: AsyncSession = Depends(get_db),
) -> GradeResponse:
    """Unlock 'Sirli baho' (Mystery Grade) explicitly by the owning student."""
    grade = (await db.execute(select(Grade).where(Grade.id == grade_id))).scalar_one_or_none()
    if grade is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Baho topilmadi.")
    if grade.student_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Faqat o'zingizga tegishli 'Sirli baho'ni ochishingiz mumkin.",
        )

    if not grade.is_revealed:
        grade.is_revealed = True
        grade.revealed_at = datetime.now(timezone.utc)
        await record_student_activity(db, student_id=current_user.id, xp_delta=10)

        parent_ids = await get_linked_parent_ids(db, current_user.id)
        if parent_ids:
            await bulk_create_notifications(
                db,
                recipient_ids=parent_ids,
                sender_id=current_user.id,
                school_id=grade.school_id,
                notification_type=NotificationType.MYSTERY_GRADE,
                priority=NotificationPriority.NORMAL,
                title=f"Sirli baho ochildi: {grade.score}",
                message=f"{current_user.full_name} o'zining sirli bahosini ochdi: {grade.score}.",
                metadata_json={"grade_id": grade.id, "score": grade.score},
            )
        await db.commit()
        await db.refresh(grade)

    return GradeResponse.model_validate(grade)


@router.post(
    "/stars/award",
    response_model=StarTransactionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def award_student_stars(
    payload: StarAwardRequest,
    current_user: User = Depends(require_roles(UserRole.TEACHER, UserRole.DIRECTOR)),
    db: AsyncSession = Depends(get_db),
) -> StarTransactionResponse:
    _, tx = await award_stars(
        db,
        student_id=payload.student_id,
        actor=current_user,
        amount=payload.amount,
        reason=payload.reason,
        class_id=payload.class_id,
    )
    await db.commit()
    await db.refresh(tx)
    return StarTransactionResponse.model_validate(tx)


@router.post(
    "/stars/penalty",
    response_model=StarTransactionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def penalize_student_stars(
    payload: StarPenaltyRequest,
    current_user: User = Depends(require_roles(UserRole.TEACHER, UserRole.DIRECTOR)),
    db: AsyncSession = Depends(get_db),
) -> StarTransactionResponse:
    """Deduct stars ('jarima') with mandatory disciplinary/unpreparedness reason."""
    _, tx = await penalize_stars(
        db,
        student_id=payload.student_id,
        actor=current_user,
        amount=payload.amount,
        reason=payload.reason,
        class_id=payload.class_id,
    )
    await db.commit()
    await db.refresh(tx)
    return StarTransactionResponse.model_validate(tx)


@router.get("/wallet/{student_id}", response_model=StarWalletResponse)
async def get_student_wallet(
    student_id: int,
    limit: int = Query(default=30, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StarWalletResponse:
    await ensure_student_access(db, current_user, student_id)
    wallet = await get_or_create_wallet(db, student_id)
    await db.commit()
    await db.refresh(wallet)

    tx_res = await db.execute(
        select(StarTransaction)
        .where(StarTransaction.student_id == student_id)
        .order_by(StarTransaction.created_at.desc())
        .limit(limit)
    )
    txs = [StarTransactionResponse.model_validate(t) for t in tx_res.scalars().all()]
    base = StarWalletResponse.model_validate(wallet).model_dump(exclude={"recent_transactions"})
    return StarWalletResponse(**base, recent_transactions=txs)


@router.post(
    "/shop/buy-grade",
    response_model=ShopPurchaseResponse,
    status_code=status.HTTP_201_CREATED,
)
async def star_shop_buy_grade_boost(
    payload: BuyGradeBoostRequest,
    current_user: User = Depends(require_roles(UserRole.STUDENT)),
    db: AsyncSession = Depends(get_db),
) -> ShopPurchaseResponse:
    purchase, remaining_balance = await buy_grade_boost(
        db,
        student=current_user,
        grade_id=payload.grade_id,
        item_code=payload.item_code,
    )
    await db.commit()
    await db.refresh(purchase)
    return ShopPurchaseResponse(
        id=purchase.id,
        student_id=purchase.student_id,
        grade_id=purchase.grade_id,
        item_code=purchase.item_code,
        stars_cost=purchase.stars_cost,
        previous_score=purchase.previous_score,
        new_score=purchase.new_score,
        remaining_balance=remaining_balance,
        transaction_id=purchase.transaction_id,
        created_at=purchase.created_at,
    )


@router.get("/leaderboard/{class_id}", response_model=ClassLeaderboardResponse)
async def get_weekly_class_leaderboard(
    class_id: int,
    notify: bool = Query(default=True, description="Dispatch notifications if a new weekly Bronze leader is crowned"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ClassLeaderboardResponse:
    cg = (await db.execute(select(ClassGroup).where(ClassGroup.id == class_id))).scalar_one_or_none()
    if cg is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sinf topilmadi.")
    ensure_same_school(current_user, cg.school_id)

    leaderboard = await compute_weekly_leaderboard(
        db,
        class_id=class_id,
        dispatch_notifications=notify,
    )
    await db.commit()
    return leaderboard


@router.get("/progress/{student_id}", response_model=StudentProgressResponse)
async def get_student_progress(
    student_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StudentProgressResponse:
    await ensure_student_access(db, current_user, student_id)
    progress = await get_or_create_progress(db, student_id)
    await db.commit()
    await db.refresh(progress)
    return StudentProgressResponse.model_validate(progress)
