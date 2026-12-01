from app.services.ai_service import ai_service
from app.services.attendance_service import (
    evaluate_free_time_radar,
    get_school_local_now,
    haversine_distance_meters,
    perform_gps_check_in,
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
from app.services.notification_service import (
    bulk_create_notifications,
    create_notification,
    get_class_student_ids,
    get_linked_parent_ids,
    get_school_director_ids,
    get_student_active_class_id,
    get_student_homeroom_teacher_id,
)
from app.services.report_service import build_one_click_report, render_one_click_report_csv

__all__ = [
    "ai_service",
    "haversine_distance_meters",
    "get_school_local_now",
    "perform_gps_check_in",
    "evaluate_free_time_radar",
    "get_or_create_wallet",
    "get_or_create_progress",
    "record_student_activity",
    "award_stars",
    "penalize_stars",
    "buy_grade_boost",
    "compute_weekly_leaderboard",
    "create_notification",
    "bulk_create_notifications",
    "get_linked_parent_ids",
    "get_school_director_ids",
    "get_student_active_class_id",
    "get_student_homeroom_teacher_id",
    "get_class_student_ids",
    "build_one_click_report",
    "render_one_click_report_csv",
]
