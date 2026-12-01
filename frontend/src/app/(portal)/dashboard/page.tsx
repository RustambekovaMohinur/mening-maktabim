"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  ArrowUpRight,
  Award,
  BookOpen,
  BrainCircuit,
  CalendarClock,
  CheckCircle2,
  Clock,
  Flame,
  Loader2,
  LockKeyhole,
  MapPin,
  ShieldAlert,
  Sparkles,
  Star,
  TrendingUp,
  Users,
} from "lucide-react";
import { useAuth } from "@/components/providers/AuthProvider";
import { useToast } from "@/components/providers/ToastProvider";
import { StatCard } from "@/components/ui/StatCard";
import { apiRequest } from "@/lib/api";
import {
  DAY_NAMES_UZ,
  formatShortTime,
  RADAR_SAFETY_LABELS,
  RADAR_SCHEDULE_LABELS,
  ROLE_LABELS,
} from "@/lib/format";
import type {
  ClassGroup,
  ClassLeaderboard,
  FreeTimeRadar,
  Grade,
  Homework,
  OneClickReport,
  SecretReportDirector,
  StarWallet,
  TeacherLeave,
  TimetableSlot,
} from "@/lib/types";

export default function DashboardPage() {
  const { user, progress } = useAuth();
  const { pushToast } = useToast();

  const [loading, setLoading] = useState(true);
  const [timetable, setTimetable] = useState<TimetableSlot[]>([]);
  const [grades, setGrades] = useState<Grade[]>([]);
  const [homeworks, setHomeworks] = useState<Homework[]>([]);
  const [wallet, setWallet] = useState<StarWallet | null>(null);
  const [radar, setRadar] = useState<FreeTimeRadar | null>(null);
  const [leaderboard, setLeaderboard] = useState<ClassLeaderboard | null>(null);
  const [report, setReport] = useState<OneClickReport | null>(null);
  const [leaves, setLeaves] = useState<TeacherLeave[]>([]);
  const [secretReports, setSecretReports] = useState<SecretReportDirector[]>([]);
  const [classes, setClasses] = useState<ClassGroup[]>([]);

  const loadDashboard = useCallback(async () => {
    if (!user) return;
    setLoading(true);
    try {
      const todayDow = new Date().getDay() === 0 ? 1 : new Date().getDay();

      const [clsRes, ttRes, hwRes, gradesRes] = await Promise.all([
        apiRequest<ClassGroup[]>("/api/v1/classes"),
        apiRequest<TimetableSlot[]>("/api/v1/timetable", {
          query: { day_of_week: todayDow },
        }),
        apiRequest<Homework[]>("/api/v1/homework"),
        apiRequest<Grade[]>("/api/v1/grades"),
      ]);

      setClasses(clsRes);
      setTimetable(ttRes);
      setHomeworks(hwRes);
      setGrades(gradesRes);

      const targetStudentId =
        user.role === "student"
          ? user.id
          : user.role === "parent" && user.linked_student_ids.length > 0
          ? user.linked_student_ids[0]
          : null;

      let childClassId: number | null = null;
      if (targetStudentId) {
        const [walletRes, radarRes] = await Promise.all([
          apiRequest<StarWallet>(`/api/v1/gamification/wallet/${targetStudentId}`).catch(() => null),
          apiRequest<FreeTimeRadar>(`/api/v1/safety/radar/${targetStudentId}`).catch(() => null),
        ]);
        setWallet(walletRes);
        setRadar(radarRes);
        childClassId = radarRes?.class_id ?? null;
      }

      if (user.role === "parent" && childClassId) {
        setTimetable(ttRes.filter((slot) => slot.class_id === childClassId));
      }

      const targetClassId =
        user.enrolled_class_ids[0] ||
        childClassId ||
        (clsRes.length > 0 ? clsRes[0].id : null);
      if (targetClassId) {
        const lbRes = await apiRequest<ClassLeaderboard>(
          `/api/v1/gamification/leaderboard/${targetClassId}`,
          { query: { notify: false } }
        ).catch(() => null);
        setLeaderboard(lbRes);
      }

      if (user.role === "director" || user.role === "teacher") {
        const [repRes, leaveRes] = await Promise.all([
          apiRequest<OneClickReport>("/api/v1/management/reports/one-click").catch(() => null),
          apiRequest<TeacherLeave[]>("/api/v1/teacher-leaves").catch(() => []),
        ]);
        setReport(repRes);
        setLeaves(leaveRes);
      }

      if (user.role === "director") {
        const secRes = await apiRequest<SecretReportDirector[]>(
          "/api/v1/management/secret-reports"
        ).catch(() => []);
        setSecretReports(secRes);
      }
    } catch (err) {
      pushToast(
        "error",
        "Bosh sahifa ma’lumotlarini yuklashda xatolik",
        err instanceof Error ? err.message : undefined
      );
    } finally {
      setLoading(false);
    }
  }, [user, pushToast]);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  if (!user) return null;

  const revealedGrades = grades.filter((g) => g.score !== null);
  const avgGrade =
    revealedGrades.length > 0
      ? (
          revealedGrades.reduce((sum, g) => sum + (g.score ?? 0), 0) /
          revealedGrades.length
        ).toFixed(2)
      : "—";
  const hiddenMysteryCount = grades.filter((g) => g.is_mystery && !g.is_revealed).length;
  const pendingLeaves = leaves.filter((l) => l.status === "pending").length;
  const newSecretCount = secretReports.filter((s) => s.status === "new").length;
  const todayDow = new Date().getDay() === 0 ? 1 : new Date().getDay();

  return (
    <div className="space-y-6">
      {/* Hero Banner */}
      <div className="relative overflow-hidden rounded-[30px] border border-indigo-200/70 bg-gradient-to-br from-indigo-700 via-violet-700 to-indigo-900 p-6 sm:p-8 text-white shadow-glow">
        <div className="relative z-10 flex flex-col justify-between gap-5 lg:flex-row lg:items-center">
          <div>
            <span className="inline-flex items-center gap-1.5 rounded-full bg-white/15 px-3 py-1 text-xs font-bold text-indigo-100 backdrop-blur-sm">
              <Sparkles className="h-3.5 w-3.5 text-amber-300" />
              {ROLE_LABELS[user.role]} paneli
            </span>
            <h1 className="mt-3 text-2xl font-extrabold tracking-tight sm:text-3xl">
              Assalomu alaykum, {user.full_name}!
            </h1>
            <p className="mt-1.5 max-w-2xl text-sm text-indigo-100/90">
              {user.school_name || "51-sonli maktab"} · Bugun {DAY_NAMES_UZ[todayDow]} kungi darslar,
              baholar, yulduzchalar va xavfsizlik holatini bir joyda kuzating.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            {user.role === "student" ? (
              <>
                <Link
                  href="/safety"
                  className="inline-flex items-center gap-2 rounded-2xl bg-emerald-500 px-4 py-2.5 text-sm font-bold text-white shadow transition hover:bg-emerald-600"
                >
                  <MapPin className="h-4 w-4" />
                  Men Keldim (GPS)
                </Link>
                <Link
                  href="/ai-study"
                  className="inline-flex items-center gap-2 rounded-2xl bg-white/15 px-4 py-2.5 text-sm font-bold text-white backdrop-blur-sm transition hover:bg-white/25"
                >
                  <BrainCircuit className="h-4 w-4" />
                  Konspekt → 10 ta test
                </Link>
              </>
            ) : null}

            {user.role === "parent" ? (
              <>
                <Link
                  href="/safety"
                  className="inline-flex items-center gap-2 rounded-2xl bg-emerald-500 px-4 py-2.5 text-sm font-bold text-white shadow transition hover:bg-emerald-600"
                >
                  <ShieldAlert className="h-4 w-4" />
                  Bo‘sh vaqt radari
                </Link>
                <Link
                  href="/ai-study"
                  className="inline-flex items-center gap-2 rounded-2xl bg-white/15 px-4 py-2.5 text-sm font-bold text-white backdrop-blur-sm transition hover:bg-white/25"
                >
                  <BookOpen className="h-4 w-4" />
                  Onlayn spravka yuborish
                </Link>
              </>
            ) : null}

            {(user.role === "teacher" || user.role === "director") ? (
              <>
                <Link
                  href="/grades"
                  className="inline-flex items-center gap-2 rounded-2xl bg-white px-4 py-2.5 text-sm font-bold text-indigo-700 shadow transition hover:bg-indigo-50"
                >
                  <BookOpen className="h-4 w-4" />
                  Jurnal va baholar
                </Link>
                <Link
                  href="/reports"
                  className="inline-flex items-center gap-2 rounded-2xl bg-white/15 px-4 py-2.5 text-sm font-bold text-white backdrop-blur-sm transition hover:bg-white/25"
                >
                  <TrendingUp className="h-4 w-4" />
                  1 tugmali hisobot
                </Link>
              </>
            ) : null}
          </div>
        </div>
      </div>

      {loading ? (
        <div className="flex items-center justify-center rounded-3xl border border-slate-200 bg-white py-20">
          <Loader2 className="h-7 w-7 animate-spin text-indigo-600" />
        </div>
      ) : (
        <>
          {/* Role-specific KPI Row */}
          {user.role === "student" || user.role === "parent" ? (
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
              <StatCard
                label="Yulduzchalar balansi"
                value={wallet ? `${wallet.balance} ★` : "0 ★"}
                sublabel={
                  wallet?.has_bronze_status
                    ? "Haftalik Bronza maqomi faol!"
                    : `Jami yig‘ilgan: ${wallet?.total_earned ?? 0} ★`
                }
                icon={<Star className="h-5 w-5" />}
                accent="amber"
              />
              <StatCard
                label="O‘rtacha baho"
                value={avgGrade}
                sublabel={
                  hiddenMysteryCount > 0
                    ? `${hiddenMysteryCount} ta yopiq 'Sirli baho' kutmoqda!`
                    : `${grades.length} ta baho qayd etilgan`
                }
                icon={<Award className="h-5 w-5" />}
                accent="indigo"
              />
              <StatCard
                label={user.role === "student" ? "Faollik seriyasi" : "Farzand holati"}
                value={
                  user.role === "student"
                    ? `${progress?.current_streak ?? 0} kun`
                    : radar
                    ? RADAR_SCHEDULE_LABELS[radar.schedule_state] || radar.schedule_state
                    : "—"
                }
                sublabel={
                  user.role === "student"
                    ? `${progress?.xp ?? 0} XP · ${progress?.level ?? 1}-daraja`
                    : radar?.class_name
                    ? `${radar.class_name} sinfi`
                    : "GPS radar faol"
                }
                icon={
                  user.role === "student" ? (
                    <Flame className="h-5 w-5" />
                  ) : (
                    <MapPin className="h-5 w-5" />
                  )
                }
                accent="emerald"
              />
              <StatCard
                label="Uyga vazifalar"
                value={homeworks.length}
                sublabel={`Bugungi darslar: ${timetable.length} soat`}
                icon={<CalendarClock className="h-5 w-5" />}
                accent="sky"
              />
            </div>
          ) : (
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
              <StatCard
                label="Jami o‘quvchilar"
                value={report?.total_students ?? 0}
                sublabel={`${classes.length} ta faol sinf`}
                icon={<Users className="h-5 w-5" />}
                accent="indigo"
              />
              <StatCard
                label="Umumiy davomat"
                value={`${report?.overall_attendance_rate_percent ?? 0}%`}
                sublabel={`Faol spravkalar: ${report?.active_spravkas_count ?? 0}`}
                icon={<CheckCircle2 className="h-5 w-5" />}
                accent="emerald"
              />
              <StatCard
                label="O‘rtacha maktab bahosi"
                value={report?.overall_average_grade ?? "—"}
                sublabel={`Test urinishlari: ${report?.total_exam_attempts ?? 0}`}
                icon={<Award className="h-5 w-5" />}
                accent="amber"
              />
              <StatCard
                label={user.role === "director" ? "Yangi maxfiy arizalar" : "Ruxsat so‘rovlari"}
                value={user.role === "director" ? newSecretCount : pendingLeaves}
                sublabel={
                  user.role === "director"
                    ? `Kutilayotgan ruxsatlar: ${pendingLeaves}`
                    : `Anti-Cheat hodisalari: ${report?.total_anticheat_incidents ?? 0}`
                }
                icon={
                  user.role === "director" ? (
                    <LockKeyhole className="h-5 w-5" />
                  ) : (
                    <Clock className="h-5 w-5" />
                  )
                }
                accent="rose"
              />
            </div>
          )}

          {/* Two-Column Content */}
          <div className="grid gap-6 lg:grid-cols-12">
            {/* Today's Live Timetable */}
            <div className="lg:col-span-7 rounded-3xl border border-slate-200/80 bg-white/90 p-6 shadow-glass">
              <div className="flex items-center justify-between gap-2">
                <div>
                  <h2 className="text-lg font-extrabold text-slate-900">
                    Bugungi dars jadvali ({DAY_NAMES_UZ[todayDow]})
                  </h2>
                  <p className="text-xs text-slate-500">
                    Jonli dars vaqtlari, xonalar va fan o‘qituvchilari
                  </p>
                </div>
                <Link
                  href="/timetable"
                  className="inline-flex items-center gap-1 rounded-xl bg-indigo-50 px-3 py-1.5 text-xs font-bold text-indigo-700 hover:bg-indigo-100"
                >
                  To‘liq jadval
                  <ArrowUpRight className="h-3.5 w-3.5" />
                </Link>
              </div>

              <div className="mt-4 space-y-2.5">
                {timetable.length === 0 ? (
                  <p className="rounded-2xl bg-slate-50 p-6 text-center text-sm text-slate-500">
                    Bugun uchun faol dars jadvali topilmadi.
                  </p>
                ) : (
                  timetable.slice(0, 6).map((slot) => (
                    <div
                      key={slot.id}
                      className="flex items-center justify-between gap-4 rounded-2xl border border-slate-100 bg-slate-50/70 p-3.5 transition hover:border-indigo-200 hover:bg-white"
                    >
                      <div className="flex items-center gap-3.5 min-w-0">
                        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-indigo-600 text-sm font-extrabold text-white">
                          {slot.period_number}
                        </div>
                        <div className="min-w-0">
                          <p className="truncate text-sm font-bold text-slate-900">
                            {slot.subject_name || `Fan #${slot.subject_id}`}
                          </p>
                          <p className="truncate text-xs text-slate-500">
                            {slot.teacher_name || "O‘qituvchi"} · {slot.class_name || ""}
                          </p>
                        </div>
                      </div>
                      <div className="text-right shrink-0">
                        <p className="text-xs font-bold text-slate-800">
                          {formatShortTime(slot.start_time)} – {formatShortTime(slot.end_time)}
                        </p>
                        <p className="mt-0.5 text-[11px] font-semibold text-indigo-600">
                          {slot.room}-xona
                        </p>
                      </div>
                    </div>
                  ))
                )}
              </div>
            </div>

            {/* Right Column: Safety Radar + Weekly Bronze Leader */}
            <div className="lg:col-span-5 space-y-6">
              {radar ? (
                <div className="rounded-3xl border border-slate-200/80 bg-white/90 p-6 shadow-glass">
                  <div className="flex items-center justify-between">
                    <h2 className="text-base font-extrabold text-slate-900">
                      Bo‘sh vaqt radari
                    </h2>
                    <Link
                      href="/safety"
                      className="text-xs font-bold text-indigo-600 hover:underline"
                    >
                      Batafsil →
                    </Link>
                  </div>
                  <div className="mt-3">
                    <span
                      className={`inline-flex items-center rounded-full border px-3 py-1 text-xs font-bold ${
                        RADAR_SAFETY_LABELS[radar.safety_status]?.colorClass ||
                        "bg-slate-100 text-slate-700 border-slate-200"
                      }`}
                    >
                      {RADAR_SAFETY_LABELS[radar.safety_status]?.label || radar.safety_status}
                    </span>
                    <p className="mt-3 text-sm leading-6 text-slate-600">
                      {radar.advisory_message}
                    </p>
                  </div>
                </div>
              ) : null}

              {leaderboard ? (
                <div className="rounded-3xl border border-amber-200/80 bg-gradient-to-br from-amber-50/80 via-white to-white p-6 shadow-glass">
                  <div className="flex items-center justify-between">
                    <div>
                      <h2 className="text-base font-extrabold text-slate-900">
                        Haftalik peshqadam · {leaderboard.class_name}
                      </h2>
                      <p className="text-xs text-slate-500">
                        {leaderboard.week_start} – {leaderboard.week_end}
                      </p>
                    </div>
                    <Link
                      href="/gamification"
                      className="text-xs font-bold text-amber-700 hover:underline"
                    >
                      Reyting →
                    </Link>
                  </div>

                  <div className="mt-4 space-y-2">
                    {leaderboard.entries.slice(0, 4).map((entry) => (
                      <div
                        key={entry.student_id}
                        className={`flex items-center justify-between rounded-2xl border p-3 ${
                          entry.bronze_status
                            ? "border-amber-300 bg-amber-100/60"
                            : "border-slate-100 bg-white"
                        }`}
                      >
                        <div className="flex items-center gap-3 min-w-0">
                          <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-xl bg-slate-900 text-xs font-extrabold text-white">
                            {entry.rank}
                          </span>
                          <div className="min-w-0">
                            <p className="truncate text-sm font-bold text-slate-900">
                              {entry.student_name}
                            </p>
                            {entry.bronze_status ? (
                              <span className="text-[11px] font-bold text-amber-800">
                                ★ Bronza maqomi sohibi
                              </span>
                            ) : null}
                          </div>
                        </div>
                        <span className="shrink-0 text-sm font-extrabold text-amber-700">
                          {entry.weekly_stars} ★
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              ) : null}
            </div>
          </div>
        </>
      )}
    </div>
  );
}
