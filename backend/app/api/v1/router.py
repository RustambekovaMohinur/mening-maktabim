from fastapi import APIRouter

from app.api.v1.endpoints import (
    ai_pedagogy,
    auth,
    gamification,
    management_reports,
    notifications,
    safety_gps,
    timetable_journal,
    users_schools,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(users_schools.router)
api_router.include_router(timetable_journal.router)
api_router.include_router(gamification.router)
api_router.include_router(ai_pedagogy.router)
api_router.include_router(safety_gps.router)
api_router.include_router(management_reports.router)
api_router.include_router(notifications.router)
