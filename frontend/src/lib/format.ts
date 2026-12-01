import type {
  AttendanceStatus,
  GradeType,
  LeaveStatus,
  SecretReportCategory,
  SecretReportStatus,
  SOSStatus,
  SpravaStatus,
  UserRole,
} from "@/lib/types";

export interface DemoAccount {
  label: string;
  role: UserRole;
  email: string;
  password: string;
  hint: string;
}

export const SEEDED_DEMO_ACCOUNTS: DemoAccount[] = [
  {
    label: "Rustamov Bahodir",
    role: "director",
    email: "director@maktab51.uz",
    password: "Director123!",
    hint: "51-maktab direktori",
  },
  {
    label: "Karimova Malika",
    role: "teacher",
    email: "matematika@maktab51.uz",
    password: "Teacher123!",
    hint: "Matematika · 9-A rahbari",
  },
  {
    label: "Toshmatov Sardorbek",
    role: "teacher",
    email: "fizika@maktab51.uz",
    password: "Teacher123!",
    hint: "Fizika va Informatika",
  },
  {
    label: "Nazarova Dilnoza",
    role: "teacher",
    email: "ingliz@maktab51.uz",
    password: "Teacher123!",
    hint: "Ingliz tili va Tarix",
  },
  {
    label: "Alimov Jasur",
    role: "student",
    email: "jasur@maktab51.uz",
    password: "Student123!",
    hint: "9-A · 35 yulduz · Sirli baho",
  },
  {
    label: "Qodirova Madina",
    role: "student",
    email: "madina@maktab51.uz",
    password: "Student123!",
    hint: "9-A · Onlayn spravka",
  },
  {
    label: "Usmonov Azizbek",
    role: "student",
    email: "azizbek@maktab51.uz",
    password: "Student123!",
    hint: "9-A o‘quvchisi",
  },
  {
    label: "Xolmatova Sevara",
    role: "student",
    email: "sevara@maktab51.uz",
    password: "Student123!",
    hint: "9-B o‘quvchisi",
  },
  {
    label: "Alimova Gulnora",
    role: "parent",
    email: "otaona.jasur@maktab51.uz",
    password: "Parent123!",
    hint: "Jasurning onasi",
  },
  {
    label: "Qodirov Akmaljon",
    role: "parent",
    email: "otaona.madina@maktab51.uz",
    password: "Parent123!",
    hint: "Madinaning otasi",
  },
];

export const ROLE_LABELS: Record<UserRole, string> = {
  director: "Maktab direktori",
  teacher: "O‘qituvchi",
  student: "O‘quvchi",
  parent: "Ota-ona",
};

export const ROLE_BADGE_CLASSES: Record<UserRole, string> = {
  director: "bg-violet-100 text-violet-800 border-violet-200",
  teacher: "bg-sky-100 text-sky-800 border-sky-200",
  student: "bg-emerald-100 text-emerald-800 border-emerald-200",
  parent: "bg-amber-100 text-amber-800 border-amber-200",
};

export const DAY_NAMES_UZ: Record<number, string> = {
  1: "Dushanba",
  2: "Seshanba",
  3: "Chorshanba",
  4: "Payshanba",
  5: "Juma",
  6: "Shanba",
  7: "Yakshanba",
};

export const GRADE_TYPE_LABELS: Record<GradeType, string> = {
  lesson: "Dars bahosi",
  control: "Nazorat ishi",
  exam: "Imtihon",
  quarter: "Choraklik",
};

export const LEAVE_STATUS_LABELS: Record<LeaveStatus, string> = {
  pending: "Ko‘rib chiqilmoqda",
  approved: "Tasdiqlandi",
  rejected: "Rad etildi",
};

export const ATTENDANCE_STATUS_LABELS: Record<AttendanceStatus, string> = {
  present: "Maktabda (Keldi)",
  late: "Kechikib keldi",
  absent: "Kelmadi",
  excused: "Uzrli (Spravka)",
  outside_geofence: "Hududdan tashqarida",
};

export const SPRAVKA_STATUS_LABELS: Record<SpravaStatus, string> = {
  pending: "Kutilmoqda",
  approved: "Qabul qilingan",
  rejected: "Rad etilgan",
  completed: "Mavzu o‘zlashtirildi",
};

export const SOS_STATUS_LABELS: Record<SOSStatus, string> = {
  active: "Faol chaqiruv",
  acknowledged: "Qabul qilindi",
  resolved: "Hal qilindi",
};

export const SECRET_CATEGORY_LABELS: Record<SecretReportCategory, string> = {
  bullying: "Tengdoshlar bosimi va muomala",
  safety: "Maktab xavfsizligi",
  academic: "O‘qish va dars jarayoni",
  teacher_conduct: "Ustozlar bilan munosabat",
  facility: "Xonalar va sharoit",
  other: "Boshqa masala",
};

export const SECRET_STATUS_LABELS: Record<SecretReportStatus, string> = {
  new: "Yangi murojaat",
  under_review: "O‘rganilmoqda",
  resolved: "Hal qilindi",
  archived: "Arxivlangan",
};

export const RADAR_SCHEDULE_LABELS: Record<string, string> = {
  in_lesson: "Hozir darsda",
  break_gap: "Tanaffus / Bo‘sh soat",
  before_school: "Dars boshlanishidan oldin",
  after_school: "Darsdan keyingi vaqt",
  weekend: "Dam olish kuni",
  no_schedule: "Bugun jadval yo‘q",
};

export const RADAR_SAFETY_LABELS: Record<
  string,
  { label: string; colorClass: string }
> = {
  safe_on_campus: {
    label: "Xavfsiz — Maktab hududida",
    colorClass: "bg-emerald-100 text-emerald-800 border-emerald-200",
  },
  on_campus_free_time: {
    label: "Maktabda — Tanaffus vaqti",
    colorClass: "bg-sky-100 text-sky-800 border-sky-200",
  },
  expected_in_school_missing: {
    label: "Diqqat — Maktabga kelgani qayd etilmagan",
    colorClass: "bg-amber-100 text-amber-900 border-amber-300",
  },
  outside_geofence_alert: {
    label: "Ogohlantirish — Maktab hududidan tashqarida",
    colorClass: "bg-rose-100 text-rose-800 border-rose-300",
  },
  excused: {
    label: "Uzrli sabab — Onlayn spravka mavjud",
    colorClass: "bg-indigo-100 text-indigo-800 border-indigo-200",
  },
  after_hours: {
    label: "Darsdan tashqari vaqt",
    colorClass: "bg-slate-100 text-slate-700 border-slate-200",
  },
};

export function formatShortTime(value: string | null | undefined): string {
  if (!value) return "—";
  return value.slice(0, 5);
}

export function formatDateUz(value: string | null | undefined): string {
  if (!value) return "—";
  const dt = new Date(value);
  if (Number.isNaN(dt.getTime())) return value;
  return dt.toLocaleDateString("uz-UZ", {
    year: "numeric",
    month: "short",
    day: "numeric",
  });
}

export function formatDateTimeUz(value: string | null | undefined): string {
  if (!value) return "—";
  const dt = new Date(value);
  if (Number.isNaN(dt.getTime())) return value;
  return dt.toLocaleString("uz-UZ", {
    year: "numeric",
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function getInitials(fullName: string): string {
  return fullName
    .split(" ")
    .filter(Boolean)
    .slice(0, 2)
    .map((p) => p[0]?.toUpperCase() || "")
    .join("");
}
