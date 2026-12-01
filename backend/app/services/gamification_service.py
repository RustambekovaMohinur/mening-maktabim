from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.academic import Grade
from app.models.enums import NotificationPriority, NotificationType, StarTxType, UserRole
from app.models.gamification import (
    ShopPurchase,
    StarTransaction,
    StarWallet,
    StudentProgress,
)
from app.models.user_school import ClassEnrollment, ClassGroup, User
from app.schemas.gamification import ClassLeaderboardResponse, LeaderboardEntry
from app.services.attendance_service import get_school_local_now
from app.services.notification_service import (
    bulk_create_notifications,
    create_notification,
    get_class_student_ids,
    get_linked_parent_ids,
    get_student_active_class_id,
)


async def get_or_create_wallet(db: AsyncSession, student_id: int) -> StarWallet:
    result = await db.execute(select(StarWallet).where(StarWallet.student_id == student_id))
    wallet = result.scalar_one_or_none()
    if wallet is None:
        wallet = StarWallet(student_id=student_id)
        db.add(wallet)
        await db.flush()
    return wallet


async def get_or_create_progress(db: AsyncSession, student_id: int) -> StudentProgress:
    result = await db.execute(
        select(StudentProgress).where(StudentProgress.student_id == student_id)
    )
    progress = result.scalar_one_or_none()
    if progress is None:
        progress = StudentProgress(student_id=student_id)
        db.add(progress)
        await db.flush()
    return progress


async def record_student_activity(
    db: AsyncSession,
    *,
    student_id: int,
    xp_delta: int,
    increment_tasks: bool = False,
    increment_exams: bool = False,
    activity_date: date | None = None,
) -> StudentProgress:
    progress = await get_or_create_progress(db, student_id)
    today = activity_date or get_school_local_now().date()

    if progress.last_activity_date is None:
        progress.current_streak = 1
    elif progress.last_activity_date == today:
        pass
    elif progress.last_activity_date == today - timedelta(days=1):
        progress.current_streak += 1
    else:
        progress.current_streak = 1

    if progress.current_streak > progress.longest_streak:
        progress.longest_streak = progress.current_streak

    progress.last_activity_date = today
    progress.xp = max(0, progress.xp + max(0, xp_delta))
    progress.level = 1 + (progress.xp // 100)

    if increment_tasks:
        progress.completed_tasks_count += 1
    if increment_exams:
        progress.completed_exams_count += 1

    await db.flush()
    return progress


async def award_stars(
    db: AsyncSession,
    *,
    student_id: int,
    actor: User,
    amount: int,
    reason: str,
    class_id: int | None = None,
) -> tuple[StarWallet, StarTransaction]:
    student_res = await db.execute(
        select(User).where(User.id == student_id, User.role == UserRole.STUDENT)
    )
    student = student_res.scalar_one_or_none()
    if student is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="O'quvchi topilmadi.")
    if actor.school_id and student.school_id and actor.school_id != student.school_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Boshqa maktab o'quvchisi.")

    resolved_class_id = class_id or await get_student_active_class_id(db, student_id)
    wallet = await get_or_create_wallet(db, student_id)
    wallet.balance += amount
    wallet.total_earned += amount

    tx = StarTransaction(
        wallet_id=wallet.id,
        student_id=student_id,
        actor_id=actor.id,
        class_id=resolved_class_id,
        tx_type=StarTxType.AWARD,
        amount=amount,
        reason=reason,
    )
    db.add(tx)
    await db.flush()

    await record_student_activity(db, student_id=student_id, xp_delta=amount * 5)

    await create_notification(
        db,
        recipient_id=student_id,
        sender_id=actor.id,
        school_id=student.school_id,
        notification_type=NotificationType.STAR_AWARD,
        priority=NotificationPriority.NORMAL,
        title=f"+{amount} yulduzcha berildi!",
        message=f"{actor.full_name} sizga {amount} ta yulduzcha berdi. Sabab: {reason}",
        metadata_json={"transaction_id": tx.id, "amount": amount, "balance": wallet.balance},
    )

    parent_ids = await get_linked_parent_ids(db, student_id)
    if parent_ids:
        await bulk_create_notifications(
            db,
            recipient_ids=parent_ids,
            sender_id=actor.id,
            school_id=student.school_id,
            notification_type=NotificationType.STAR_AWARD,
            priority=NotificationPriority.LOW,
            title=f"Farzandingiz +{amount} yulduzcha oldi",
            message=f"{student.full_name}ga {actor.full_name} tomonidan {amount} ta yulduzcha berildi. Sabab: {reason}",
            metadata_json={"student_id": student_id, "amount": amount},
        )

    return wallet, tx


async def penalize_stars(
    db: AsyncSession,
    *,
    student_id: int,
    actor: User,
    amount: int,
    reason: str,
    class_id: int | None = None,
) -> tuple[StarWallet, StarTransaction]:
    student_res = await db.execute(
        select(User).where(User.id == student_id, User.role == UserRole.STUDENT)
    )
    student = student_res.scalar_one_or_none()
    if student is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="O'quvchi topilmadi.")
    if actor.school_id and student.school_id and actor.school_id != student.school_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Boshqa maktab o'quvchisi.")

    resolved_class_id = class_id or await get_student_active_class_id(db, student_id)
    wallet = await get_or_create_wallet(db, student_id)

    actual_deduction = min(wallet.balance, amount)
    wallet.balance = max(0, wallet.balance - amount)
    wallet.total_penalties += amount

    tx = StarTransaction(
        wallet_id=wallet.id,
        student_id=student_id,
        actor_id=actor.id,
        class_id=resolved_class_id,
        tx_type=StarTxType.PENALTY,
        amount=-abs(amount),
        reason=reason,
    )
    db.add(tx)
    await db.flush()

    await create_notification(
        db,
        recipient_id=student_id,
        sender_id=actor.id,
        school_id=student.school_id,
        notification_type=NotificationType.STAR_PENALTY,
        priority=NotificationPriority.HIGH,
        title=f"-{amount} yulduzcha jarima",
        message=f"{actor.full_name} tomonidan {amount} yulduzcha jarima yozildi (yechildi: {actual_deduction}). Sabab: {reason}",
        metadata_json={"transaction_id": tx.id, "penalty": amount, "balance": wallet.balance},
    )

    parent_ids = await get_linked_parent_ids(db, student_id)
    if parent_ids:
        await bulk_create_notifications(
            db,
            recipient_ids=parent_ids,
            sender_id=actor.id,
            school_id=student.school_id,
            notification_type=NotificationType.STAR_PENALTY,
            priority=NotificationPriority.HIGH,
            title=f"Jarima xabarnomasi: {student.full_name}",
            message=f"{actor.full_name} tomonidan -{amount} yulduzcha jarima berildi. Sabab: {reason}",
            metadata_json={"student_id": student_id, "penalty": amount, "reason": reason},
        )

    return wallet, tx


async def buy_grade_boost(
    db: AsyncSession,
    *,
    student: User,
    grade_id: int,
    item_code: str = "grade_boost_plus_one",
) -> tuple[ShopPurchase, int]:
    cost = settings.STAR_SHOP_GRADE_BOOST_COST

    grade_res = await db.execute(select(Grade).where(Grade.id == grade_id))
    grade = grade_res.scalar_one_or_none()
    if grade is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Baho topilmadi.")
    if grade.student_id != student.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Faqat o'zingizga tegishli bahoni yaxshilashingiz mumkin.",
        )
    if grade.is_mystery and not grade.is_revealed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Avval 'Sirli baho'ni oching, so'ngra Star Shop orqali yaxshilashingiz mumkin.",
        )
    if grade.boosted_by_stars:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ushbu baho avval yulduzchalar bilan yaxshilangan.",
        )
    if grade.score >= settings.STAR_SHOP_MAX_SCORE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ushbu baho allaqachon maksimal (5.0) qiymatda.",
        )
    if grade.score < settings.STAR_SHOP_MIN_ELIGIBLE_SCORE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Yaxshilash uchun baho kamida {settings.STAR_SHOP_MIN_ELIGIBLE_SCORE} bo'lishi kerak.",
        )

    wallet = await get_or_create_wallet(db, student.id)
    if wallet.balance < cost:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Yulduzchalar yetarli emas. Kerak: {cost}, mavjud: {wallet.balance}.",
        )

    previous_score = grade.score
    new_score = min(settings.STAR_SHOP_MAX_SCORE, round(previous_score + 1.0, 2))

    wallet.balance -= cost
    wallet.total_spent += cost

    grade.original_score = previous_score
    grade.score = new_score
    grade.boosted_by_stars = True

    tx = StarTransaction(
        wallet_id=wallet.id,
        student_id=student.id,
        actor_id=student.id,
        class_id=grade.class_id,
        tx_type=StarTxType.SHOP_PURCHASE,
        amount=-cost,
        reason=f"Star Shop: Baho #{grade.id} yaxshilandi ({previous_score} -> {new_score})",
        reference_grade_id=grade.id,
    )
    db.add(tx)
    await db.flush()

    purchase = ShopPurchase(
        student_id=student.id,
        wallet_id=wallet.id,
        grade_id=grade.id,
        transaction_id=tx.id,
        item_code=item_code,
        stars_cost=cost,
        previous_score=previous_score,
        new_score=new_score,
    )
    db.add(purchase)
    await db.flush()

    await record_student_activity(db, student_id=student.id, xp_delta=15)

    # Notify teacher and parents
    parent_ids = await get_linked_parent_ids(db, student.id)
    recipients = set(parent_ids)
    recipients.add(grade.teacher_id)
    await bulk_create_notifications(
        db,
        recipient_ids=recipients,
        sender_id=student.id,
        school_id=student.school_id,
        notification_type=NotificationType.GRADE,
        priority=NotificationPriority.NORMAL,
        title="Star Shop: Baho yaxshilandi",
        message=(
            f"{student.full_name} {cost} ta yulduzcha evaziga bahosini "
            f"{previous_score} dan {new_score} ga ko'tardi."
        ),
        metadata_json={"grade_id": grade.id, "purchase_id": purchase.id},
    )

    return purchase, wallet.balance


async def compute_weekly_leaderboard(
    db: AsyncSession,
    *,
    class_id: int,
    dispatch_notifications: bool = True,
) -> ClassLeaderboardResponse:
    class_res = await db.execute(select(ClassGroup).where(ClassGroup.id == class_id))
    class_group = class_res.scalar_one_or_none()
    if class_group is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sinf topilmadi.")

    local_now = get_school_local_now()
    week_start = local_now.date() - timedelta(days=local_now.weekday())  # Monday
    week_end = week_start + timedelta(days=6)  # Sunday

    week_start_utc = datetime.combine(week_start, time.min, tzinfo=local_now.tzinfo).astimezone(
        timezone.utc
    )
    week_end_utc = datetime.combine(
        week_end + timedelta(days=1), time.min, tzinfo=local_now.tzinfo
    ).astimezone(timezone.utc)

    # Fetch all active students in the class
    students_res = await db.execute(
        select(User)
        .join(ClassEnrollment, ClassEnrollment.student_id == User.id)
        .where(
            ClassEnrollment.class_id == class_id,
            ClassEnrollment.is_active.is_(True),
            User.role == UserRole.STUDENT,
        )
        .order_by(User.full_name.asc())
    )
    students = list(students_res.scalars().all())
    student_ids = [s.id for s in students]

    if not student_ids:
        return ClassLeaderboardResponse(
            class_id=class_group.id,
            class_name=class_group.name,
            week_start=week_start,
            week_end=week_end,
            bronze_winner_id=None,
            bronze_winner_name=None,
            entries=[],
        )

    # Aggregate weekly net star transactions (awards + bonuses + penalties; shop purchases excluded from weekly earned score)
    weekly_tx_res = await db.execute(
        select(
            StarTransaction.student_id,
            func.coalesce(func.sum(StarTransaction.amount), 0).label("weekly_stars"),
        )
        .where(
            StarTransaction.student_id.in_(student_ids),
            StarTransaction.tx_type.in_([StarTxType.AWARD, StarTxType.BONUS, StarTxType.PENALTY]),
            StarTransaction.created_at >= week_start_utc,
            StarTransaction.created_at < week_end_utc,
        )
        .group_by(StarTransaction.student_id)
    )
    weekly_map: dict[int, int] = {row[0]: int(row[1]) for row in weekly_tx_res.all()}

    # Load wallets & progress
    wallets: dict[int, StarWallet] = {}
    for sid in student_ids:
        wallets[sid] = await get_or_create_wallet(db, sid)

    progress_res = await db.execute(
        select(StudentProgress).where(StudentProgress.student_id.in_(student_ids))
    )
    progress_map: dict[int, StudentProgress] = {
        p.student_id: p for p in progress_res.scalars().all()
    }

    # Sort descending by weekly_stars, then total_balance, then XP, then full_name
    ranked_students = sorted(
        students,
        key=lambda s: (
            -weekly_map.get(s.id, 0),
            -wallets[s.id].balance,
            -(progress_map[s.id].xp if s.id in progress_map else 0),
            s.full_name,
        ),
    )

    top_student = ranked_students[0] if ranked_students else None
    top_weekly_stars = weekly_map.get(top_student.id, 0) if top_student else 0
    bronze_winner: User | None = top_student if (top_student and top_weekly_stars > 0) else None

    newly_crowned = False
    for s in ranked_students:
        w = wallets[s.id]
        if bronze_winner and s.id == bronze_winner.id:
            if not (w.has_bronze_status and w.bronze_week_start == week_start):
                newly_crowned = True
            w.has_bronze_status = True
            w.bronze_week_start = week_start
        else:
            if w.has_bronze_status:
                w.has_bronze_status = False

    await db.flush()

    if dispatch_notifications and bronze_winner and newly_crowned:
        classmate_ids = await get_class_student_ids(db, class_id)
        await bulk_create_notifications(
            db,
            recipient_ids=classmate_ids,
            school_id=class_group.school_id,
            notification_type=NotificationType.BRONZE_STATUS,
            priority=NotificationPriority.NORMAL,
            title=f"Haftalik Bronza Maqomi — {class_group.name}!",
            message=(
                f"Tabriklaymiz! {bronze_winner.full_name} joriy haftada {top_weekly_stars} "
                f"yulduzcha to'plab {class_group.name} sinfida 'Bronza Maqomi' sohibi bo'ldi!"
            ),
            metadata_json={
                "class_id": class_id,
                "winner_id": bronze_winner.id,
                "weekly_stars": top_weekly_stars,
                "week_start": week_start.isoformat(),
            },
        )

    entries: list[LeaderboardEntry] = []
    for idx, s in enumerate(ranked_students, start=1):
        w = wallets[s.id]
        p = progress_map.get(s.id)
        entries.append(
            LeaderboardEntry(
                rank=idx,
                student_id=s.id,
                student_name=s.full_name,
                weekly_stars=weekly_map.get(s.id, 0),
                total_balance=w.balance,
                bronze_status=bool(bronze_winner and s.id == bronze_winner.id),
                xp=p.xp if p else 0,
                current_streak=p.current_streak if p else 0,
            )
        )

    return ClassLeaderboardResponse(
        class_id=class_group.id,
        class_name=class_group.name,
        week_start=week_start,
        week_end=week_end,
        bronze_winner_id=bronze_winner.id if bronze_winner else None,
        bronze_winner_name=bronze_winner.full_name if bronze_winner else None,
        entries=entries,
    )
