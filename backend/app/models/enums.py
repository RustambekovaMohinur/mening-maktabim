from enum import Enum


class UserRole(str, Enum):
    DIRECTOR = "director"
    TEACHER = "teacher"
    STUDENT = "student"
    PARENT = "parent"


class GradeType(str, Enum):
    LESSON = "lesson"
    CONTROL = "control"
    EXAM = "exam"
    QUARTER = "quarter"


class LeaveStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class HomeworkSubmissionStatus(str, Enum):
    SUBMITTED = "submitted"
    GRADED = "graded"
    RETURNED = "returned"


class StarTxType(str, Enum):
    AWARD = "award"
    PENALTY = "penalty"
    SHOP_PURCHASE = "shop_purchase"
    BONUS = "bonus"


class ExamStatus(str, Enum):
    IN_PROGRESS = "in_progress"
    SUBMITTED = "submitted"
    TERMINATED_ANTICHEAT = "terminated_anticheat"


class ViolationType(str, Enum):
    TAB_SWITCH = "tab_switch"
    FOCUS_LOSS = "focus_loss"
    COPY_ATTEMPT = "copy_attempt"
    DEVTOOLS_OPEN = "devtools_open"
    WINDOW_BLUR = "window_blur"


class SpravaStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    COMPLETED = "completed"


class AttendanceStatus(str, Enum):
    PRESENT = "present"
    LATE = "late"
    ABSENT = "absent"
    EXCUSED = "excused"
    OUTSIDE_GEOFENCE = "outside_geofence"


class SOSStatus(str, Enum):
    ACTIVE = "active"
    ACKNOWLEDGED = "acknowledged"
    RESOLVED = "resolved"


class SecretReportCategory(str, Enum):
    BULLYING = "bullying"
    SAFETY = "safety"
    ACADEMIC = "academic"
    TEACHER_CONDUCT = "teacher_conduct"
    FACILITY = "facility"
    OTHER = "other"


class SecretReportStatus(str, Enum):
    NEW = "new"
    UNDER_REVIEW = "under_review"
    RESOLVED = "resolved"
    ARCHIVED = "archived"


class NotificationType(str, Enum):
    GRADE = "grade"
    MYSTERY_GRADE = "mystery_grade"
    LEAVE_ALERT = "leave_alert"
    STAR_AWARD = "star_award"
    STAR_PENALTY = "star_penalty"
    BRONZE_STATUS = "bronze_status"
    ANTICHEAT_ALERT = "anticheat_alert"
    ATTENDANCE = "attendance"
    SOS_EMERGENCY = "sos_emergency"
    SPRAVKA = "spravka"
    HOMEWORK = "homework"
    SECRET_REPORT = "secret_report"
    SYSTEM = "system"


class NotificationPriority(str, Enum):
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    CRITICAL = "critical"
