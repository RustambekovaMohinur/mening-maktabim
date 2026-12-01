"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import {
  BookOpen,
  CalendarClock,
  CheckCircle2,
  ClipboardList,
  Clock,
  FilePlus2,
  Loader2,
  Send,
  UserCheck,
  XCircle,
} from "lucide-react";
import { useAuth } from "@/components/providers/AuthProvider";
import { useToast } from "@/components/providers/ToastProvider";
import { EmptyState } from "@/components/ui/EmptyState";
import { apiRequest } from "@/lib/api";
import {
  DAY_NAMES_UZ,
  formatDateTimeUz,
  formatDateUz,
  formatShortTime,
  LEAVE_STATUS_LABELS,
} from "@/lib/format";
import type {
  ClassGroup,
  Homework,
  HomeworkSubmission,
  Lesson,
  Subject,
  TeacherLeave,
  TimetableSlot,
  User,
} from "@/lib/types";

type ActiveTab = "timetable" | "lessons" | "homework" | "leaves";

export default function TimetableJournalPage() {
  const { user, refreshProgress } = useAuth();
  const { pushToast } = useToast();

  const [activeTab, setActiveTab] = useState<ActiveTab>("timetable");
  const [selectedDay, setSelectedDay] = useState<number>(() => {
    const d = new Date().getDay();
    return d === 0 ? 1 : d;
  });
  const [selectedClassId, setSelectedClassId] = useState<string>("");

  const [loading, setLoading] = useState(true);
  const [classes, setClasses] = useState<ClassGroup[]>([]);
  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [teachers, setTeachers] = useState<User[]>([]);
  const [classStudents, setClassStudents] = useState<User[]>([]);
  const [slots, setSlots] = useState<TimetableSlot[]>([]);
  const [lessons, setLessons] = useState<Lesson[]>([]);
  const [homeworks, setHomeworks] = useState<Homework[]>([]);
  const [leaves, setLeaves] = useState<TeacherLeave[]>([]);

  // Homework submissions drawer
  const [expandedHwId, setExpandedHwId] = useState<number | null>(null);
  const [submissions, setSubmissions] = useState<HomeworkSubmission[]>([]);
  const [loadingSubs, setLoadingSubs] = useState(false);
  const [submissionText, setSubmissionText] = useState("");
  const [gradeInputs, setGradeInputs] = useState<Record<number, { score: string; feedback: string }>>({});

  // Create lesson form
  const [lessonTopic, setLessonTopic] = useState("");
  const [lessonDesc, setLessonDesc] = useState("");
  const [lessonSubjectId, setLessonSubjectId] = useState("");
  const [lessonDate, setLessonDate] = useState(() => new Date().toISOString().slice(0, 10));

  // Create homework form
  const [hwTitle, setHwTitle] = useState("");
  const [hwDesc, setHwDesc] = useState("");
  const [hwSubjectId, setHwSubjectId] = useState("");
  const [hwDueDate, setHwDueDate] = useState(() => {
    const dt = new Date(Date.now() + 2 * 86400000);
    return dt.toISOString().slice(0, 16);
  });

  // Teacher leave request form
  const [leaveDate, setLeaveDate] = useState(() => {
    const dt = new Date(Date.now() + 86400000);
    return dt.toISOString().slice(0, 10);
  });
  const [leavePeriods, setLeavePeriods] = useState<number[]>([1, 2]);
  const [leaveReason, setLeaveReason] = useState("");
  const [leaveSubTeacherId, setLeaveSubTeacherId] = useState("");
  const [reviewNotes, setReviewNotes] = useState<Record<number, string>>({});

  const [busy, setBusy] = useState(false);

  const loadData = useCallback(async () => {
    if (!user) return;
    setLoading(true);
    try {
      const [clsRes, subjRes] = await Promise.all([
        apiRequest<ClassGroup[]>("/api/v1/classes"),
        apiRequest<Subject[]>("/api/v1/subjects"),
      ]);
      setClasses(clsRes);
      setSubjects(subjRes);

      const effectiveClassId =
        selectedClassId ||
        (user.enrolled_class_ids[0] ? String(user.enrolled_class_ids[0]) : clsRes[0] ? String(clsRes[0].id) : "");

      if (!selectedClassId && effectiveClassId) {
        setSelectedClassId(effectiveClassId);
      }
      if (subjRes[0]) {
        setLessonSubjectId((prev) => prev || String(subjRes[0].id));
        setHwSubjectId((prev) => prev || String(subjRes[0].id));
      }

      const classQuery = effectiveClassId ? { class_id: Number(effectiveClassId) } : {};

      const [ttRes, lesRes, hwRes] = await Promise.all([
        apiRequest<TimetableSlot[]>("/api/v1/timetable", { query: classQuery }),
        apiRequest<Lesson[]>("/api/v1/lessons", { query: classQuery }),
        apiRequest<Homework[]>("/api/v1/homework", { query: classQuery }),
      ]);
      setSlots(ttRes);
      setLessons(lesRes);
      setHomeworks(hwRes);

      if (effectiveClassId) {
        const stuRes = await apiRequest<User[]>(
          `/api/v1/classes/${effectiveClassId}/students`
        ).catch(() => []);
        setClassStudents(stuRes);
      }

      if (user.role === "teacher" || user.role === "director") {
        const [leaveRes, teacherRes] = await Promise.all([
          apiRequest<TeacherLeave[]>("/api/v1/teacher-leaves"),
          apiRequest<User[]>("/api/v1/users", { query: { role: "teacher" } }),
        ]);
        setLeaves(leaveRes);
        setTeachers(teacherRes);
      }
    } catch (err) {
      pushToast(
        "error",
        "Ma’lumotlarni yuklashda xatolik",
        err instanceof Error ? err.message : undefined
      );
    } finally {
      setLoading(false);
    }
  }, [user, selectedClassId, pushToast]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const subjectNameMap = useMemo(() => {
    const map: Record<number, string> = {};
    subjects.forEach((s) => {
      map[s.id] = s.name;
    });
    return map;
  }, [subjects]);

  const teacherNameMap = useMemo(() => {
    const map: Record<number, string> = {};
    teachers.forEach((t) => {
      map[t.id] = t.full_name;
    });
    return map;
  }, [teachers]);

  const studentNameMap = useMemo(() => {
    const map: Record<number, string> = {};
    classStudents.forEach((s) => {
      map[s.id] = s.full_name;
    });
    return map;
  }, [classStudents]);

  const daySlots = useMemo(
    () =>
      slots
        .filter((s) => s.day_of_week === selectedDay)
        .sort((a, b) => a.period_number - b.period_number),
    [slots, selectedDay]
  );

  const loadHomeworkSubmissions = async (homeworkId: number) => {
    if (expandedHwId === homeworkId) {
      setExpandedHwId(null);
      return;
    }
    setExpandedHwId(homeworkId);
    setLoadingSubs(true);
    try {
      const subs = await apiRequest<HomeworkSubmission[]>(
        `/api/v1/homework/${homeworkId}/submissions`
      );
      setSubmissions(subs);
    } catch (err) {
      pushToast(
        "error",
        "Vazifa javoblarini yuklashda xatolik",
        err instanceof Error ? err.message : undefined
      );
    } finally {
      setLoadingSubs(false);
    }
  };

  const handleCreateLesson = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedClassId || !lessonSubjectId) return;
    setBusy(true);
    try {
      await apiRequest<Lesson>("/api/v1/lessons", {
        method: "POST",
        body: {
          class_id: Number(selectedClassId),
          subject_id: Number(lessonSubjectId),
          lesson_date: lessonDate,
          topic: lessonTopic,
          description: lessonDesc || undefined,
        },
      });
      setLessonTopic("");
      setLessonDesc("");
      pushToast("success", "Yangi dars mavzusi qo‘shildi");
      await loadData();
    } catch (err) {
      pushToast("error", "Dars yaratishda xatolik", err instanceof Error ? err.message : undefined);
    } finally {
      setBusy(false);
    }
  };

  const handleCreateHomework = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedClassId || !hwSubjectId) return;
    setBusy(true);
    try {
      await apiRequest<Homework>("/api/v1/homework", {
        method: "POST",
        body: {
          class_id: Number(selectedClassId),
          subject_id: Number(hwSubjectId),
          title: hwTitle,
          description: hwDesc,
          due_date: new Date(hwDueDate).toISOString(),
          max_score: 5,
        },
      });
      setHwTitle("");
      setHwDesc("");
      pushToast("success", "Uyga vazifa e’lon qilindi", "Sinf o‘quvchilariga xabar yuborildi.");
      await loadData();
    } catch (err) {
      pushToast("error", "Uyga vazifa yaratishda xatolik", err instanceof Error ? err.message : undefined);
    } finally {
      setBusy(false);
    }
  };

  const handleSubmitHomework = async (homeworkId: number) => {
    if (!submissionText.trim()) {
      pushToast("warning", "Javob matnini kiriting");
      return;
    }
    setBusy(true);
    try {
      await apiRequest<HomeworkSubmission>(`/api/v1/homework/${homeworkId}/submit`, {
        method: "POST",
        body: { content_text: submissionText.trim() },
      });
      setSubmissionText("");
      pushToast("success", "Uyga vazifa topshirildi!", "+15 XP qo‘shildi.");
      await refreshProgress();
      const subs = await apiRequest<HomeworkSubmission[]>(
        `/api/v1/homework/${homeworkId}/submissions`
      );
      setSubmissions(subs);
    } catch (err) {
      pushToast("error", "Topshirishda xatolik", err instanceof Error ? err.message : undefined);
    } finally {
      setBusy(false);
    }
  };

  const handleGradeSubmission = async (submissionId: number, homeworkId: number) => {
    const entry = gradeInputs[submissionId];
    const score = Number(entry?.score || 5);
    setBusy(true);
    try {
      await apiRequest<HomeworkSubmission>(
        `/api/v1/homework/submissions/${submissionId}/grade`,
        {
          method: "POST",
          body: {
            teacher_score: score,
            teacher_feedback: entry?.feedback || "Yaxshi bajarilgan",
          },
        }
      );
      pushToast("success", "Topshiriq baholandi");
      const subs = await apiRequest<HomeworkSubmission[]>(
        `/api/v1/homework/${homeworkId}/submissions`
      );
      setSubmissions(subs);
    } catch (err) {
      pushToast("error", "Baholashda xatolik", err instanceof Error ? err.message : undefined);
    } finally {
      setBusy(false);
    }
  };

  const togglePeriod = (period: number) => {
    setLeavePeriods((prev) =>
      prev.includes(period) ? prev.filter((p) => p !== period) : [...prev, period].sort()
    );
  };

  const handleCreateLeave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (leavePeriods.length === 0) {
      pushToast("warning", "Kamida bitta dars soatini tanlang");
      return;
    }
    setBusy(true);
    try {
      await apiRequest<TeacherLeave>("/api/v1/teacher-leaves", {
        method: "POST",
        body: {
          leave_date: leaveDate,
          period_numbers: leavePeriods,
          reason: leaveReason,
          substitute_teacher_id: leaveSubTeacherId ? Number(leaveSubTeacherId) : undefined,
        },
      });
      setLeaveReason("");
      pushToast("success", "Ruxsatnoma so‘rovi yuborildi", "Maktab direktoriga xabarnoma jo‘natildi.");
      await loadData();
    } catch (err) {
      pushToast("error", "So‘rov yuborishda xatolik", err instanceof Error ? err.message : undefined);
    } finally {
      setBusy(false);
    }
  };

  const handleReviewLeave = async (leaveId: number, decision: "approved" | "rejected") => {
    setBusy(true);
    try {
      const updated = await apiRequest<TeacherLeave>(
        `/api/v1/teacher-leaves/${leaveId}/review`,
        {
          method: "PATCH",
          body: {
            status: decision,
            review_note: reviewNotes[leaveId] || undefined,
          },
        }
      );
      pushToast(
        "success",
        decision === "approved" ? "Ruxsatnoma tasdiqlandi" : "Ruxsatnoma rad etildi",
        `${updated.notified_users_count} nafar foydalanuvchiga xabarnoma yuborildi.`
      );
      await loadData();
    } catch (err) {
      pushToast("error", "Ko‘rib chiqishda xatolik", err instanceof Error ? err.message : undefined);
    } finally {
      setBusy(false);
    }
  };

  if (!user) return null;
  const canManageAcademics = user.role === "teacher" || user.role === "director";

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-extrabold tracking-tight text-slate-900">
            Jonli dars jadvali va kundalik vazifalar
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Haftalik darslar, mavzular, uyga vazifalar va o‘qituvchi ruxsatnomalari
          </p>
        </div>

        {classes.length > 0 ? (
          <select
            value={selectedClassId}
            onChange={(e) => setSelectedClassId(e.target.value)}
            className="rounded-2xl border border-slate-200 bg-white px-4 py-2.5 text-sm font-bold text-slate-800 shadow-sm outline-none focus:border-indigo-500"
          >
            {classes.map((cls) => (
              <option key={cls.id} value={cls.id}>
                {cls.name} sinfi ({cls.academic_year})
              </option>
            ))}
          </select>
        ) : null}
      </div>

      {/* Tabs */}
      <div className="flex flex-wrap gap-2 rounded-2xl border border-slate-200/80 bg-white/80 p-1.5 shadow-sm">
        {[
          { id: "timetable", label: "Jonli dars jadvali", icon: CalendarClock },
          { id: "lessons", label: "Dars mavzulari", icon: BookOpen },
          { id: "homework", label: "Uyga vazifalar", icon: ClipboardList },
          ...(canManageAcademics
            ? [{ id: "leaves", label: "O‘qituvchi ruxsatnomasi", icon: UserCheck }]
            : []),
        ].map((tab) => {
          const Icon = tab.icon;
          const active = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              type="button"
              onClick={() => setActiveTab(tab.id as ActiveTab)}
              className={`inline-flex items-center gap-2 rounded-xl px-4 py-2.5 text-sm font-bold transition ${
                active
                  ? "bg-indigo-600 text-white shadow-sm"
                  : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
              }`}
            >
              <Icon className="h-4 w-4" />
              {tab.label}
            </button>
          );
        })}
      </div>

      {loading ? (
        <div className="flex items-center justify-center rounded-3xl border border-slate-200 bg-white py-20">
          <Loader2 className="h-7 w-7 animate-spin text-indigo-600" />
        </div>
      ) : null}

      {/* TAB 1: TIMETABLE */}
      {!loading && activeTab === "timetable" ? (
        <div className="space-y-4">
          <div className="flex flex-wrap gap-2">
            {[1, 2, 3, 4, 5, 6].map((day) => (
              <button
                key={day}
                type="button"
                onClick={() => setSelectedDay(day)}
                className={`rounded-2xl border px-4 py-2 text-sm font-bold transition ${
                  selectedDay === day
                    ? "border-indigo-600 bg-indigo-600 text-white shadow-sm"
                    : "border-slate-200 bg-white text-slate-700 hover:border-indigo-300"
                }`}
              >
                {DAY_NAMES_UZ[day]}
              </button>
            ))}
          </div>

          {daySlots.length === 0 ? (
            <EmptyState
              icon={<CalendarClock className="h-6 w-6" />}
              title="Ushbu kunda dars jadvali yo‘q"
              description="Boshqa hafta kunini yoki boshqa sinfni tanlab ko‘ring."
            />
          ) : (
            <div className="grid gap-3 md:grid-cols-2">
              {daySlots.map((slot) => (
                <div
                  key={slot.id}
                  className="flex items-center justify-between gap-4 rounded-3xl border border-slate-200/80 bg-white p-5 shadow-glass transition hover:border-indigo-300"
                >
                  <div className="flex items-center gap-4 min-w-0">
                    <div className="flex h-12 w-12 shrink-0 flex-col items-center justify-center rounded-2xl bg-gradient-to-br from-indigo-600 to-violet-600 text-white shadow">
                      <span className="text-[10px] font-semibold uppercase opacity-80">Soat</span>
                      <span className="text-base font-extrabold leading-none">
                        {slot.period_number}
                      </span>
                    </div>
                    <div className="min-w-0">
                      <h3 className="truncate text-base font-extrabold text-slate-900">
                        {slot.subject_name || subjectNameMap[slot.subject_id] || "Fan"}
                      </h3>
                      <p className="mt-0.5 truncate text-xs font-medium text-slate-500">
                        {slot.teacher_name || "O‘qituvchi"} · {slot.class_name || ""}
                      </p>
                      <div className="mt-2 inline-flex items-center gap-1.5 rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-bold text-slate-700">
                        <Clock className="h-3.5 w-3.5 text-indigo-600" />
                        {formatShortTime(slot.start_time)} – {formatShortTime(slot.end_time)}
                      </div>
                    </div>
                  </div>
                  <div className="rounded-2xl bg-indigo-50 px-3.5 py-2 text-center shrink-0">
                    <p className="text-[10px] font-bold uppercase text-indigo-500">Xona</p>
                    <p className="text-sm font-extrabold text-indigo-800">{slot.room}</p>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      ) : null}

      {/* TAB 2: LESSONS */}
      {!loading && activeTab === "lessons" ? (
        <div className="grid gap-6 lg:grid-cols-12">
          {canManageAcademics ? (
            <form
              onSubmit={handleCreateLesson}
              className="lg:col-span-4 space-y-4 rounded-3xl border border-slate-200 bg-white p-6 shadow-glass h-fit"
            >
              <div className="flex items-center gap-2">
                <FilePlus2 className="h-5 w-5 text-indigo-600" />
                <h2 className="text-base font-extrabold text-slate-900">Yangi dars qo‘shish</h2>
              </div>
              <div>
                <label className="text-xs font-bold text-slate-600">Fan</label>
                <select
                  value={lessonSubjectId}
                  onChange={(e) => setLessonSubjectId(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm font-semibold"
                >
                  {subjects.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.name}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="text-xs font-bold text-slate-600">Dars sanasi</label>
                <input
                  type="date"
                  required
                  value={lessonDate}
                  onChange={(e) => setLessonDate(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm font-semibold"
                />
              </div>
              <div>
                <label className="text-xs font-bold text-slate-600">Mavzu nomi</label>
                <input
                  type="text"
                  required
                  minLength={2}
                  value={lessonTopic}
                  onChange={(e) => setLessonTopic(e.target.value)}
                  placeholder="Masalan: Kvadrat tenglamalar"
                  className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm"
                />
              </div>
              <div>
                <label className="text-xs font-bold text-slate-600">Qisqacha izoh</label>
                <textarea
                  rows={3}
                  value={lessonDesc}
                  onChange={(e) => setLessonDesc(e.target.value)}
                  placeholder="Dars rejasi va asosiy formulalar..."
                  className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm"
                />
              </div>
              <button
                type="submit"
                disabled={busy}
                className="w-full rounded-xl bg-indigo-600 py-2.5 text-sm font-bold text-white hover:bg-indigo-700 disabled:opacity-50"
              >
                {busy ? "Saqlanmoqda..." : "Darsni saqlash"}
              </button>
            </form>
          ) : null}

          <div className={`${canManageAcademics ? "lg:col-span-8" : "lg:col-span-12"} space-y-3`}>
            {lessons.length === 0 ? (
              <EmptyState
                icon={<BookOpen className="h-6 w-6" />}
                title="Hozircha dars mavzulari kiritilmagan"
                description="O‘qituvchi yangi dars mavzularini qo‘shganda shu yerda ko‘rinadi."
              />
            ) : (
              lessons.map((lesson) => (
                <div
                  key={lesson.id}
                  className="rounded-3xl border border-slate-200/80 bg-white p-5 shadow-glass"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="rounded-full bg-indigo-50 px-3 py-1 text-xs font-bold text-indigo-700">
                      {subjectNameMap[lesson.subject_id] || `Fan #${lesson.subject_id}`}
                    </span>
                    <span className="text-xs font-semibold text-slate-500">
                      {formatDateUz(lesson.lesson_date)}
                    </span>
                  </div>
                  <h3 className="mt-2.5 text-base font-extrabold text-slate-900">
                    {lesson.topic}
                  </h3>
                  {lesson.description ? (
                    <p className="mt-1.5 text-sm leading-6 text-slate-600">{lesson.description}</p>
                  ) : null}
                </div>
              ))
            )}
          </div>
        </div>
      ) : null}

      {/* TAB 3: HOMEWORK */}
      {!loading && activeTab === "homework" ? (
        <div className="grid gap-6 lg:grid-cols-12">
          {canManageAcademics ? (
            <form
              onSubmit={handleCreateHomework}
              className="lg:col-span-4 space-y-4 rounded-3xl border border-slate-200 bg-white p-6 shadow-glass h-fit"
            >
              <h2 className="text-base font-extrabold text-slate-900">Uyga vazifa berish</h2>
              <div>
                <label className="text-xs font-bold text-slate-600">Fan</label>
                <select
                  value={hwSubjectId}
                  onChange={(e) => setHwSubjectId(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm font-semibold"
                >
                  {subjects.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.name}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="text-xs font-bold text-slate-600">Sarlavha</label>
                <input
                  type="text"
                  required
                  value={hwTitle}
                  onChange={(e) => setHwTitle(e.target.value)}
                  placeholder="Masalan: 15–20 misollar"
                  className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm"
                />
              </div>
              <div>
                <label className="text-xs font-bold text-slate-600">Topshiriq sharti</label>
                <textarea
                  rows={3}
                  required
                  value={hwDesc}
                  onChange={(e) => setHwDesc(e.target.value)}
                  placeholder="Vazifa tavsifini yozing..."
                  className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm"
                />
              </div>
              <div>
                <label className="text-xs font-bold text-slate-600">Topshirish muddati</label>
                <input
                  type="datetime-local"
                  required
                  value={hwDueDate}
                  onChange={(e) => setHwDueDate(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm"
                />
              </div>
              <button
                type="submit"
                disabled={busy}
                className="w-full rounded-xl bg-indigo-600 py-2.5 text-sm font-bold text-white hover:bg-indigo-700 disabled:opacity-50"
              >
                {busy ? "Yuborilmoqda..." : "Vazifani e’lon qilish"}
              </button>
            </form>
          ) : null}

          <div className={`${canManageAcademics ? "lg:col-span-8" : "lg:col-span-12"} space-y-4`}>
            {homeworks.length === 0 ? (
              <EmptyState
                icon={<ClipboardList className="h-6 w-6" />}
                title="Uyga vazifalar topilmadi"
                description="Tanlangan sinf uchun hozircha uyga vazifa berilmagan."
              />
            ) : (
              homeworks.map((hw) => {
                const isOpen = expandedHwId === hw.id;
                return (
                  <div
                    key={hw.id}
                    className="rounded-3xl border border-slate-200/80 bg-white p-5 shadow-glass"
                  >
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div>
                        <span className="rounded-full bg-sky-50 px-3 py-1 text-xs font-bold text-sky-700">
                          {subjectNameMap[hw.subject_id] || `Fan #${hw.subject_id}`}
                        </span>
                        <h3 className="mt-2 text-base font-extrabold text-slate-900">
                          {hw.title}
                        </h3>
                        <p className="mt-1 text-sm text-slate-600">{hw.description}</p>
                        <p className="mt-2 text-xs font-semibold text-amber-700">
                          Muddat: {formatDateTimeUz(hw.due_date)} · Maksimal ball: {hw.max_score}
                        </p>
                      </div>
                      <button
                        type="button"
                        onClick={() => loadHomeworkSubmissions(hw.id)}
                        className="rounded-xl border border-indigo-200 bg-indigo-50 px-3.5 py-2 text-xs font-bold text-indigo-700 hover:bg-indigo-100"
                      >
                        {isOpen
                          ? "Yopish"
                          : user.role === "student"
                          ? "Topshirish / Holat"
                          : "Javoblarni ko‘rish"}
                      </button>
                    </div>

                    {isOpen ? (
                      <div className="mt-4 border-t border-slate-100 pt-4 space-y-4">
                        {user.role === "student" ? (
                          <div className="space-y-2.5">
                            <textarea
                              rows={3}
                              value={submissionText}
                              onChange={(e) => setSubmissionText(e.target.value)}
                              placeholder="Uyga vazifa yechimingizni shu yerga yozing..."
                              className="w-full rounded-2xl border border-slate-200 bg-slate-50 p-3 text-sm outline-none focus:border-indigo-500 focus:bg-white"
                            />
                            <button
                              type="button"
                              disabled={busy}
                              onClick={() => handleSubmitHomework(hw.id)}
                              className="inline-flex items-center gap-2 rounded-xl bg-emerald-600 px-4 py-2 text-xs font-bold text-white hover:bg-emerald-700 disabled:opacity-50"
                            >
                              <Send className="h-3.5 w-3.5" />
                              Vazifani topshirish
                            </button>
                          </div>
                        ) : null}

                        {loadingSubs ? (
                          <p className="text-xs text-slate-500">Javoblar yuklanmoqda...</p>
                        ) : submissions.length === 0 ? (
                          <p className="text-xs text-slate-500">Hali javob topshirilmagan.</p>
                        ) : (
                          <div className="space-y-3">
                            {submissions.map((sub) => (
                              <div
                                key={sub.id}
                                className="rounded-2xl border border-slate-200/80 bg-slate-50/70 p-4"
                              >
                                <div className="flex flex-wrap items-center justify-between gap-2">
                                  <span className="text-xs font-bold text-slate-700">
                                    {studentNameMap[sub.student_id] || `O‘quvchi #${sub.student_id}`} ·{" "}
                                    {formatDateTimeUz(sub.submitted_at)}
                                  </span>
                                  <span
                                    className={`rounded-full px-2.5 py-0.5 text-[11px] font-bold ${
                                      sub.status === "graded"
                                        ? "bg-emerald-100 text-emerald-800"
                                        : "bg-amber-100 text-amber-800"
                                    }`}
                                  >
                                    {sub.status === "graded"
                                      ? `Baholangan: ${sub.teacher_score}`
                                      : "Tekshirilmoqda"}
                                  </span>
                                </div>
                                <p className="mt-2 text-sm text-slate-800">{sub.content_text}</p>
                                {sub.teacher_feedback ? (
                                  <p className="mt-2 text-xs font-medium text-emerald-700">
                                    Ustoz izohi: {sub.teacher_feedback}
                                  </p>
                                ) : null}

                                {canManageAcademics ? (
                                  <div className="mt-3 flex flex-wrap items-center gap-2">
                                    <input
                                      type="number"
                                      min={1}
                                      max={hw.max_score}
                                      step="0.5"
                                      placeholder="Ball (1–5)"
                                      value={gradeInputs[sub.id]?.score ?? String(sub.teacher_score ?? 5)}
                                      onChange={(e) =>
                                        setGradeInputs((prev) => ({
                                          ...prev,
                                          [sub.id]: {
                                            score: e.target.value,
                                            feedback: prev[sub.id]?.feedback ?? "",
                                          },
                                        }))
                                      }
                                      className="w-24 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-bold"
                                    />
                                    <input
                                      type="text"
                                      placeholder="Ustoz izohi"
                                      value={gradeInputs[sub.id]?.feedback ?? sub.teacher_feedback ?? ""}
                                      onChange={(e) =>
                                        setGradeInputs((prev) => ({
                                          ...prev,
                                          [sub.id]: {
                                            score: prev[sub.id]?.score ?? "5",
                                            feedback: e.target.value,
                                          },
                                        }))
                                      }
                                      className="flex-1 min-w-[160px] rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs"
                                    />
                                    <button
                                      type="button"
                                      disabled={busy}
                                      onClick={() => handleGradeSubmission(sub.id, hw.id)}
                                      className="rounded-xl bg-indigo-600 px-3.5 py-1.5 text-xs font-bold text-white hover:bg-indigo-700"
                                    >
                                      Baholash
                                    </button>
                                  </div>
                                ) : null}
                              </div>
                            ))}
                          </div>
                        )}
                      </div>
                    ) : null}
                  </div>
                );
              })
            )}
          </div>
        </div>
      ) : null}

      {/* TAB 4: TEACHER LEAVES */}
      {!loading && activeTab === "leaves" && canManageAcademics ? (
        <div className="grid gap-6 lg:grid-cols-12">
          {user.role === "teacher" ? (
            <form
              onSubmit={handleCreateLeave}
              className="lg:col-span-5 space-y-4 rounded-3xl border border-slate-200 bg-white p-6 shadow-glass h-fit"
            >
              <h2 className="text-base font-extrabold text-slate-900">
                Ruxsatnoma so‘rovi yuborish
              </h2>
              <p className="text-xs text-slate-500">
                Direktor tasdiqlaganda o‘quvchilar va ota-onalarga avtomatik ogohlantirish yuboriladi.
              </p>
              <div>
                <label className="text-xs font-bold text-slate-600">Sana</label>
                <input
                  type="date"
                  required
                  value={leaveDate}
                  onChange={(e) => setLeaveDate(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm font-semibold"
                />
              </div>
              <div>
                <label className="text-xs font-bold text-slate-600">Qaysi dars soatlari?</label>
                <div className="mt-1.5 flex flex-wrap gap-2">
                  {[1, 2, 3, 4, 5, 6].map((p) => (
                    <button
                      key={p}
                      type="button"
                      onClick={() => togglePeriod(p)}
                      className={`h-9 w-11 rounded-xl text-xs font-bold transition ${
                        leavePeriods.includes(p)
                          ? "bg-indigo-600 text-white"
                          : "bg-slate-100 text-slate-700 hover:bg-slate-200"
                      }`}
                    >
                      {p}-soat
                    </button>
                  ))}
                </div>
              </div>
              <div>
                <label className="text-xs font-bold text-slate-600">
                  O‘rinbosar o‘qituvchi (ixtiyoriy)
                </label>
                <select
                  value={leaveSubTeacherId}
                  onChange={(e) => setLeaveSubTeacherId(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm font-semibold"
                >
                  <option value="">Tanlanmagan</option>
                  {teachers
                    .filter((t) => t.id !== user.id)
                    .map((t) => (
                      <option key={t.id} value={t.id}>
                        {t.full_name}
                      </option>
                    ))}
                </select>
              </div>
              <div>
                <label className="text-xs font-bold text-slate-600">Sabab</label>
                <textarea
                  rows={3}
                  required
                  minLength={5}
                  value={leaveReason}
                  onChange={(e) => setLeaveReason(e.target.value)}
                  placeholder="Masalan: Malaka oshirish seminari yoki shaxsiy uzrli sabab..."
                  className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm"
                />
              </div>
              <button
                type="submit"
                disabled={busy}
                className="w-full rounded-xl bg-indigo-600 py-2.5 text-sm font-bold text-white hover:bg-indigo-700 disabled:opacity-50"
              >
                {busy ? "Yuborilmoqda..." : "Direktorga yuborish"}
              </button>
            </form>
          ) : null}

          <div className={`${user.role === "teacher" ? "lg:col-span-7" : "lg:col-span-12"} space-y-4`}>
            {leaves.length === 0 ? (
              <EmptyState
                icon={<UserCheck className="h-6 w-6" />}
                title="Ruxsatnoma so‘rovlari yo‘q"
                description="O‘qituvchilar tomonidan yuborilgan so‘rovlar shu yerda ko‘rinadi."
              />
            ) : (
              leaves.map((lv) => (
                <div
                  key={lv.id}
                  className="rounded-3xl border border-slate-200 bg-white p-5 shadow-glass"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <p className="text-sm font-extrabold text-slate-900">
                        {teacherNameMap[lv.teacher_id] || `O‘qituvchi #${lv.teacher_id}`}
                      </p>
                      <p className="text-xs text-slate-500">
                        Sana: {formatDateUz(lv.leave_date)} · Dars soatlari:{" "}
                        {lv.period_numbers.join(", ")}-soatlar
                      </p>
                    </div>
                    <span
                      className={`rounded-full px-3 py-1 text-xs font-bold ${
                        lv.status === "approved"
                          ? "bg-emerald-100 text-emerald-800"
                          : lv.status === "rejected"
                          ? "bg-rose-100 text-rose-800"
                          : "bg-amber-100 text-amber-800"
                      }`}
                    >
                      {LEAVE_STATUS_LABELS[lv.status]}
                    </span>
                  </div>

                  <p className="mt-3 text-sm text-slate-700">{lv.reason}</p>
                  {lv.substitute_teacher_id ? (
                    <p className="mt-1.5 text-xs font-semibold text-indigo-700">
                      O‘rinbosar: {teacherNameMap[lv.substitute_teacher_id] || `#${lv.substitute_teacher_id}`}
                    </p>
                  ) : null}
                  {lv.review_note ? (
                    <p className="mt-1.5 text-xs text-slate-500">Direktor izohi: {lv.review_note}</p>
                  ) : null}

                  {user.role === "director" && lv.status === "pending" ? (
                    <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-slate-100 pt-4">
                      <input
                        type="text"
                        placeholder="Izoh (ixtiyoriy)"
                        value={reviewNotes[lv.id] ?? ""}
                        onChange={(e) =>
                          setReviewNotes((prev) => ({ ...prev, [lv.id]: e.target.value }))
                        }
                        className="flex-1 min-w-[180px] rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs"
                      />
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => handleReviewLeave(lv.id, "approved")}
                        className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-3.5 py-2 text-xs font-bold text-white hover:bg-emerald-700"
                      >
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        Tasdiqlash
                      </button>
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => handleReviewLeave(lv.id, "rejected")}
                        className="inline-flex items-center gap-1.5 rounded-xl bg-rose-600 px-3.5 py-2 text-xs font-bold text-white hover:bg-rose-700"
                      >
                        <XCircle className="h-3.5 w-3.5" />
                        Rad etish
                      </button>
                    </div>
                  ) : null}
                </div>
              ))
            )}
          </div>
        </div>
      ) : null}
    </div>
  );
}
