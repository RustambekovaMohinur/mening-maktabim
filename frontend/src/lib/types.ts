export type UserRole = "director" | "teacher" | "student" | "parent";

export type GradeType = "lesson" | "control" | "exam" | "quarter";
export type LeaveStatus = "pending" | "approved" | "rejected";
export type HomeworkSubmissionStatus = "submitted" | "graded" | "returned";
export type StarTxType = "award" | "penalty" | "shop_purchase" | "bonus";
export type ExamStatus = "in_progress" | "submitted" | "terminated_anticheat";
export type ViolationType =
  | "tab_switch"
  | "focus_loss"
  | "copy_attempt"
  | "devtools_open"
  | "window_blur";
export type SpravaStatus = "pending" | "approved" | "rejected" | "completed";
export type AttendanceStatus = "present" | "late" | "absent" | "excused" | "outside_geofence";
export type SOSStatus = "active" | "acknowledged" | "resolved";
export type SecretReportCategory =
  | "bullying"
  | "safety"
  | "academic"
  | "teacher_conduct"
  | "facility"
  | "other";
export type SecretReportStatus = "new" | "under_review" | "resolved" | "archived";
export type NotificationPriority = "low" | "normal" | "high" | "critical";

export interface User {
  id: number;
  school_id: number | null;
  email: string;
  phone: string | null;
  full_name: string;
  role: UserRole;
  is_active: boolean;
  avatar_url: string | null;
  created_at: string;
}

export interface MeResponse extends User {
  school_name: string | null;
  enrolled_class_ids: number[];
  linked_student_ids: number[];
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in_minutes: number;
  user: User;
}

export interface PublicSchoolOption {
  id: number;
  name: string;
  code: string;
}

export interface BootstrapStatusResponse {
  needs_bootstrap: boolean;
  schools: PublicSchoolOption[];
}

export interface School {
  id: number;
  name: string;
  code: string;
  region: string;
  district: string;
  address: string;
  phone: string | null;
  latitude: number;
  longitude: number;
  geofence_radius_meters: number;
  is_active: boolean;
  created_at: string;
}

export interface ClassGroup {
  id: number;
  school_id: number;
  name: string;
  grade_level: number;
  academic_year: string;
  homeroom_teacher_id: number | null;
  created_at: string;
}

export interface Subject {
  id: number;
  school_id: number;
  name: string;
  code: string;
  description: string | null;
  created_at: string;
}

export interface ParentStudentLink {
  id: number;
  parent_id: number;
  student_id: number;
  relationship_type: string;
  created_at: string;
}

export interface TimetableSlot {
  id: number;
  school_id: number;
  class_id: number;
  subject_id: number;
  teacher_id: number;
  day_of_week: number;
  period_number: number;
  start_time: string;
  end_time: string;
  room: string;
  is_active: boolean;
  subject_name: string | null;
  teacher_name: string | null;
  class_name: string | null;
}

export interface Lesson {
  id: number;
  school_id: number;
  class_id: number;
  subject_id: number;
  teacher_id: number;
  timetable_slot_id: number | null;
  lesson_date: string;
  topic: string;
  description: string | null;
  materials_url: string | null;
  created_at: string;
}

export interface Homework {
  id: number;
  school_id: number;
  lesson_id: number | null;
  class_id: number;
  subject_id: number;
  teacher_id: number;
  title: string;
  description: string;
  due_date: string;
  max_score: number;
  created_at: string;
}

export interface HomeworkSubmission {
  id: number;
  homework_id: number;
  student_id: number;
  content_text: string;
  attachment_url: string | null;
  status: HomeworkSubmissionStatus;
  teacher_score: number | null;
  teacher_feedback: string | null;
  submitted_at: string;
  graded_at: string | null;
}

export interface Grade {
  id: number;
  school_id: number;
  student_id: number;
  class_id: number;
  subject_id: number;
  teacher_id: number;
  lesson_id: number | null;
  grade_type: GradeType;
  score: number | null;
  quarter: number | null;
  comment: string | null;
  is_mystery: boolean;
  is_revealed: boolean;
  revealed_at: string | null;
  boosted_by_stars: boolean;
  original_score: number | null;
  graded_at: string;
}

export interface TeacherLeave {
  id: number;
  school_id: number;
  teacher_id: number;
  leave_date: string;
  period_numbers: number[];
  reason: string;
  substitute_teacher_id: number | null;
  status: LeaveStatus;
  reviewed_by_id: number | null;
  review_note: string | null;
  reviewed_at: string | null;
  created_at: string;
  notified_users_count: number;
}

export interface StarTransaction {
  id: number;
  wallet_id: number;
  student_id: number;
  actor_id: number | null;
  class_id: number | null;
  tx_type: StarTxType;
  amount: number;
  reason: string;
  reference_grade_id: number | null;
  created_at: string;
}

export interface StarWallet {
  id: number;
  student_id: number;
  balance: number;
  total_earned: number;
  total_spent: number;
  total_penalties: number;
  has_bronze_status: boolean;
  bronze_week_start: string | null;
  updated_at: string;
  recent_transactions: StarTransaction[];
}

export interface ShopPurchase {
  id: number;
  student_id: number;
  grade_id: number;
  item_code: string;
  stars_cost: number;
  previous_score: number;
  new_score: number;
  remaining_balance: number;
  transaction_id: number;
  created_at: string;
}

export interface LeaderboardEntry {
  rank: number;
  student_id: number;
  student_name: string;
  weekly_stars: number;
  total_balance: number;
  bronze_status: boolean;
  xp: number;
  current_streak: number;
}

export interface ClassLeaderboard {
  class_id: number;
  class_name: string;
  week_start: string;
  week_end: string;
  bronze_winner_id: number | null;
  bronze_winner_name: string | null;
  entries: LeaderboardEntry[];
}

export interface StudentProgress {
  student_id: number;
  xp: number;
  level: number;
  current_streak: number;
  longest_streak: number;
  last_activity_date: string | null;
  completed_tasks_count: number;
  completed_exams_count: number;
  updated_at: string;
}

export interface ExamQuestionPublic {
  id: number;
  question_index: number;
  question_text: string;
  options: string[];
}

export interface ExamResponse {
  id: number;
  school_id: number;
  note_submission_id: number | null;
  subject_id: number;
  class_id: number | null;
  created_by_id: number;
  student_id: number | null;
  title: string;
  description: string | null;
  max_violations: number;
  time_limit_minutes: number;
  ai_provider_used: string;
  generation_mode: string;
  created_at: string;
  questions: ExamQuestionPublic[];
  active_attempt_id: number | null;
}

export interface ExamAttemptResponse {
  id: number;
  exam_id: number;
  student_id: number;
  status: ExamStatus;
  started_at: string;
  submitted_at: string | null;
  correct_count: number;
  total_questions: number;
  score_percent: number;
  grade_equivalent: number | null;
  violation_count: number;
  terminated_reason: string | null;
  xp_earned: number;
}

export interface AntiCheatViolationResponse {
  violation_id: number;
  attempt_id: number;
  exam_id: number;
  violation_type: ViolationType;
  violation_count: number;
  max_violations: number;
  attempt_status: ExamStatus;
  exam_terminated: boolean;
  teacher_notified: boolean;
  occurred_at: string;
}

export interface CatchUpQuestion {
  question_index: number;
  question_text: string;
  options: string[];
  correct_option_index: number | null;
  explanation: string | null;
}

export interface CatchUpQuiz {
  id: number;
  spravka_id: number;
  student_id: number;
  topic: string;
  questions: CatchUpQuestion[];
  is_completed: boolean;
  score_percent: number | null;
  completed_at: string | null;
}

export interface OnlineSpravka {
  id: number;
  school_id: number;
  student_id: number;
  submitted_by_id: number;
  lesson_id: number | null;
  subject_id: number | null;
  absence_date: string;
  reason: string;
  document_reference: string;
  status: SpravaStatus;
  catchup_summary: string;
  ai_provider_used: string;
  generation_mode: string;
  created_at: string;
  catchup_quiz: CatchUpQuiz | null;
}

export interface AttendanceLog {
  id: number;
  school_id: number;
  student_id: number;
  class_id: number | null;
  attendance_date: string;
  check_in_time: string;
  latitude: number | null;
  longitude: number | null;
  accuracy_meters: number | null;
  distance_meters: number | null;
  status: AttendanceStatus;
  source: string;
  note: string | null;
  geofence_radius_meters?: number | null;
  parents_notified_count?: number;
}

export interface RadarSlotSummary {
  slot_id: number;
  period_number: number;
  subject_name: string;
  teacher_name: string;
  room: string;
  start_time: string;
  end_time: string;
}

export interface FreeTimeRadar {
  student_id: number;
  student_name: string;
  class_id: number | null;
  class_name: string | null;
  evaluated_at: string;
  school_timezone: string;
  day_of_week: number;
  schedule_state: string;
  current_slot: RadarSlotSummary | null;
  next_slot: RadarSlotSummary | null;
  latest_attendance_status: AttendanceStatus | null;
  last_check_in_time: string | null;
  last_latitude: number | null;
  last_longitude: number | null;
  last_distance_meters: number | null;
  safety_status: string;
  advisory_message: string;
}

export interface SOSAlert {
  id: number;
  school_id: number;
  student_id: number;
  latitude: number | null;
  longitude: number | null;
  message: string | null;
  status: SOSStatus;
  acknowledged_by_id: number | null;
  acknowledged_at: string | null;
  created_at: string;
  notified_recipients_count: number;
}

export interface SecretReportAck {
  id: number;
  masked_sender_ref: string;
  category: SecretReportCategory;
  status: SecretReportStatus;
  created_at: string;
  message: string;
}

export interface SecretReportDirector {
  id: number;
  school_id: number;
  masked_sender_ref: string;
  category: SecretReportCategory;
  subject_title: string;
  content: string;
  status: SecretReportStatus;
  director_response: string | null;
  reviewed_by_id: number | null;
  reviewed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface StudentReportRow {
  student_id: number;
  student_name: string;
  class_name: string | null;
  attendance_records: number;
  present_count: number;
  excused_count: number;
  outside_geofence_count: number;
  attendance_rate_percent: number;
  average_grade: number | null;
  star_balance: number;
  stars_awarded: number;
  stars_penalties: number;
  exam_attempts: number;
  average_exam_score: number | null;
  anticheat_violations: number;
  active_spravkas: number;
}

export interface OneClickReport {
  generated_at: string;
  school_id: number;
  school_name: string;
  class_id: number | null;
  class_name: string | null;
  date_from: string | null;
  date_to: string | null;
  total_students: number;
  overall_attendance_rate_percent: number;
  overall_average_grade: number | null;
  total_stars_awarded: number;
  total_stars_penalties: number;
  total_exam_attempts: number;
  average_exam_score_percent: number | null;
  total_anticheat_incidents: number;
  active_spravkas_count: number;
  students: StudentReportRow[];
}

export interface NotificationItem {
  id: number;
  school_id: number | null;
  recipient_id: number;
  sender_id: number | null;
  notification_type: string;
  priority: NotificationPriority;
  title: string;
  message: string;
  metadata_json: Record<string, unknown> | null;
  is_read: boolean;
  read_at: string | null;
  created_at: string;
}

export interface NotificationListResponse {
  total: number;
  unread_count: number;
  items: NotificationItem[];
}
