from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import StarTxType


class StarAwardRequest(BaseModel):
    student_id: int
    class_id: int | None = None
    amount: int = Field(..., ge=1, le=50)
    reason: str = Field(..., min_length=3, max_length=500)


class StarPenaltyRequest(BaseModel):
    student_id: int
    class_id: int | None = None
    amount: int = Field(..., ge=1, le=50, description="Positive integer of stars to deduct (jarima)")
    reason: str = Field(..., min_length=3, max_length=500, description="Mandatory disciplinary/unpreparedness reason")


class StarTransactionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    wallet_id: int
    student_id: int
    actor_id: int | None
    class_id: int | None
    tx_type: StarTxType
    amount: int
    reason: str
    reference_grade_id: int | None
    created_at: datetime


class StarWalletResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    student_id: int
    balance: int
    total_earned: int
    total_spent: int
    total_penalties: int
    has_bronze_status: bool
    bronze_week_start: date | None
    updated_at: datetime
    recent_transactions: list[StarTransactionResponse] = Field(default_factory=list)


class BuyGradeBoostRequest(BaseModel):
    grade_id: int
    item_code: str = Field(default="grade_boost_plus_one", max_length=64)


class ShopPurchaseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    student_id: int
    grade_id: int
    item_code: str
    stars_cost: int
    previous_score: float
    new_score: float
    remaining_balance: int
    transaction_id: int
    created_at: datetime


class LeaderboardEntry(BaseModel):
    rank: int
    student_id: int
    student_name: str
    weekly_stars: int
    total_balance: int
    bronze_status: bool
    xp: int
    current_streak: int


class ClassLeaderboardResponse(BaseModel):
    class_id: int
    class_name: str
    week_start: date
    week_end: date
    bronze_winner_id: int | None
    bronze_winner_name: str | None
    entries: list[LeaderboardEntry]


class StudentProgressResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    student_id: int
    xp: int
    level: int
    current_streak: int
    longest_streak: int
    last_activity_date: date | None
    completed_tasks_count: int
    completed_exams_count: int
    updated_at: datetime
