from __future__ import annotations

from datetime import date, datetime, time

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import AttendanceStatus, SOSStatus


class GPSCheckInRequest(BaseModel):
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    accuracy_meters: float | None = Field(default=None, ge=0.0, le=5000.0)
    note: str | None = Field(default=None, max_length=300)


class AttendanceLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    school_id: int
    student_id: int
    class_id: int | None
    attendance_date: date
    check_in_time: datetime
    latitude: float | None
    longitude: float | None
    accuracy_meters: float | None
    distance_meters: float | None
    status: AttendanceStatus
    source: str
    note: str | None
    geofence_radius_meters: float | None = None
    parents_notified_count: int = 0


class RadarSlotSummary(BaseModel):
    slot_id: int
    period_number: int
    subject_name: str
    teacher_name: str
    room: str
    start_time: time
    end_time: time


class FreeTimeRadarResponse(BaseModel):
    student_id: int
    student_name: str
    class_id: int | None
    class_name: str | None
    evaluated_at: datetime
    school_timezone: str
    day_of_week: int
    schedule_state: str  # in_lesson | break_gap | before_school | after_school | weekend | no_schedule
    current_slot: RadarSlotSummary | None = None
    next_slot: RadarSlotSummary | None = None
    latest_attendance_status: AttendanceStatus | None = None
    last_check_in_time: datetime | None = None
    last_latitude: float | None = None
    last_longitude: float | None = None
    last_distance_meters: float | None = None
    safety_status: str  # safe_on_campus | on_campus_free_time | expected_in_school_missing | outside_geofence_alert | after_hours | excused
    advisory_message: str


class SOSCreateRequest(BaseModel):
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)
    message: str | None = Field(default="Shoshilinch yordam kerak! (SOS)", max_length=500)


class SOSResolveRequest(BaseModel):
    status: SOSStatus


class SOSAlertResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    school_id: int
    student_id: int
    latitude: float | None
    longitude: float | None
    message: str | None
    status: SOSStatus
    acknowledged_by_id: int | None
    acknowledged_at: datetime | None
    created_at: datetime
    notified_recipients_count: int = 0
