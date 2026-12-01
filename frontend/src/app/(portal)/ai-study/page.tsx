"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  BookOpenCheck,
  BrainCircuit,
  CheckCircle2,
  FileCheck2,
  FileText,
  Loader2,
  Lock,
  Send,
  ShieldAlert,
  Sparkles,
} from "lucide-react";
import { useAuth } from "@/components/providers/AuthProvider";
import { useToast } from "@/components/providers/ToastProvider";
import { EmptyState } from "@/components/ui/EmptyState";
import { apiRequest } from "@/lib/api";
import { formatDateUz, SPRAVKA_STATUS_LABELS } from "@/lib/format";
import type {
  AntiCheatViolationResponse,
  CatchUpQuiz,
  ExamAttemptResponse,
  ExamResponse,
  Lesson,
  OnlineSpravka,
  Subject,
  User,
  ViolationType,
} from "@/lib/types";

export default function AIStudyPage() {
  const { user, refreshProgress } = useAuth();
  const { pushToast } = useToast();

  const [tab, setTab] = useState<"notes" | "spravka">(
    user?.role === "parent" ? "spravka" : "notes"
  );
  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [lessons, setLessons] = useState<Lesson[]>([]);
  const [spravkas, setSpravkas] = useState<OnlineSpravka[]>([]);
  const [linkedChildren, setLinkedChildren] = useState<Record<number, string>>({});
  const [loadingInit, setLoadingInit] = useState(true);

  // Notes-to-Test state
  const [noteSubjectId, setNoteSubjectId] = useState("");
  const [noteTitle, setNoteTitle] = useState("");
  const [noteText, setNoteText] = useState("");
  const [noteImageUrl, setNoteImageUrl] = useState("");
  const [generatingExam, setGeneratingExam] = useState(false);

  // Active Exam + Anti-Cheat state
  const [activeExam, setActiveExam] = useState<ExamResponse | null>(null);
  const [examAnswers, setExamAnswers] = useState<Record<string, number>>({});
  const [examResult, setExamResult] = useState<ExamAttemptResponse | null>(null);
  const [submittingExam, setSubmittingExam] = useState(false);
  const [violationCount, setViolationCount] = useState(0);
  const [examTerminated, setExamTerminated] = useState(false);
  const [terminatedMessage, setTerminatedMessage] = useState<string | null>(null);
  const lastViolationTsRef = useRef<number>(0);

  // Online Spravka form state
  const [sprStudentId, setSprStudentId] = useState("");
  const [sprSubjectId, setSprSubjectId] = useState("");
  const [sprLessonId, setSprLessonId] = useState("");
  const [sprDate, setSprDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [sprReason, setSprReason] = useState("");
  const [sprDocRef, setSprDocRef] = useState("");
  const [sprTopicOverride, setSprTopicOverride] = useState("");
  const [submittingSpravka, setSubmittingSpravka] = useState(false);

  // Catch-up quiz answers per spravka_id
  const [quizAnswers, setQuizAnswers] = useState<Record<number, number[]>>({});
  const [submittingQuizId, setSubmittingQuizId] = useState<number | null>(null);

  const loadInitial = useCallback(async () => {
    if (!user) return;
    setLoadingInit(true);
    try {
      const [subjRes, lesRes, sprRes] = await Promise.all([
        apiRequest<Subject[]>("/api/v1/subjects"),
        apiRequest<Lesson[]>("/api/v1/lessons"),
        apiRequest<OnlineSpravka[]>("/api/v1/ai/online-spravka"),
      ]);
      setSubjects(subjRes);
      setLessons(lesRes);
      setSpravkas(sprRes);

      if (subjRes[0]) {
        setNoteSubjectId((prev) => prev || String(subjRes[0].id));
        setSprSubjectId((prev) => prev || String(subjRes[0].id));
      }
      if (user.role === "parent" && user.linked_student_ids.length > 0) {
        setSprStudentId((prev) => prev || String(user.linked_student_ids[0]));
        const childProfiles = await Promise.all(
          user.linked_student_ids.map((sid) =>
            apiRequest<User>(`/api/v1/users/${sid}`).catch(() => null)
          )
        );
        const childMap: Record<number, string> = {};
        childProfiles.forEach((c) => {
          if (c) childMap[c.id] = c.full_name;
        });
        setLinkedChildren(childMap);
      }
      if (user.role === "parent") {
        setTab("spravka");
      }
    } catch (err) {
      pushToast(
        "error",
        "AI darsxona ma’lumotlarini yuklashda xatolik",
        err instanceof Error ? err.message : undefined
      );
    } finally {
      setLoadingInit(false);
    }
  }, [user, pushToast]);

  useEffect(() => {
    loadInitial();
  }, [loadInitial]);

  // Real AI Anti-Cheat event sender (visibilitychange, blur, copy)
  const triggerAntiCheatViolation = useCallback(
    async (violationType: ViolationType, details: string) => {
      if (!activeExam || !user || user.role !== "student") return;
      if (examTerminated || examResult) return;

      const now = Date.now();
      if (now - lastViolationTsRef.current < 1600) return;
      lastViolationTsRef.current = now;

      try {
        const res = await apiRequest<AntiCheatViolationResponse>(
          `/api/v1/exams/${activeExam.id}/violation`,
          {
            method: "POST",
            body: { violation_type: violationType, details },
          }
        );
        setViolationCount(res.violation_count);
        if (res.exam_terminated || res.attempt_status === "terminated_anticheat") {
          setExamTerminated(true);
          setTerminatedMessage(
            "Test paytida chetga chiqish chegarasi buzildi. Imtihon avtomatik yopildi va ustozingizga xabar yuborildi."
          );
          pushToast(
            "error",
            "AI Anti-Cheat: Test to‘xtatildi!",
            "Qoidabuzarlik chegarasidan oshdi — ustoz ogohlantirildi."
          );
        } else {
          pushToast(
            "warning",
            `AI Anti-Cheat ogohlantirish (${res.violation_count}/${res.max_violations})`,
            "Test davomida boshqa oynaga o‘tmang va matn nusxalamang!"
          );
        }
      } catch {
        // If already terminated or submitted, keep locked
      }
    },
    [activeExam, user, examTerminated, examResult, pushToast]
  );

  useEffect(() => {
    const isTakingExam =
      Boolean(activeExam) &&
      user?.role === "student" &&
      !examTerminated &&
      !examResult;

    if (!isTakingExam) return;

    const onVisibilityChange = () => {
      if (document.hidden) {
        void triggerAntiCheatViolation(
          "tab_switch",
          "O‘quvchi test vaqtida boshqa brauzer varag‘iga o‘tdi"
        );
      }
    };
    const onWindowBlur = () => {
      void triggerAntiCheatViolation(
        "window_blur",
        "O‘quvchi test oynasidan e’tiborni boshqa oynaga o‘tkazdi"
      );
    };
    const onCopy = () => {
      void triggerAntiCheatViolation(
        "copy_attempt",
        "O‘quvchi test savolini nusxalashga urindi"
      );
    };

    document.addEventListener("visibilitychange", onVisibilityChange);
    window.addEventListener("blur", onWindowBlur);
    document.addEventListener("copy", onCopy);

    return () => {
      document.removeEventListener("visibilitychange", onVisibilityChange);
      window.removeEventListener("blur", onWindowBlur);
      document.removeEventListener("copy", onCopy);
    };
  }, [activeExam, user, examTerminated, examResult, triggerAntiCheatViolation]);

  const handleGenerateTest = async (e: React.FormEvent) => {
    e.preventDefault();
    if (noteText.trim().length < 30) {
      pushToast(
        "warning",
        "Konspekt matni qisqa",
        "Sifatli 10 ta test tuzish uchun kamida 30 ta belgi yozing."
      );
      return;
    }
    setGeneratingExam(true);
    try {
      const exam = await apiRequest<ExamResponse>("/api/v1/ai/notes-to-test", {
        method: "POST",
        body: {
          subject_id: Number(noteSubjectId),
          title: noteTitle.trim(),
          note_text: noteText.trim(),
          image_reference_url: noteImageUrl.trim() || undefined,
          max_violations: 2,
          time_limit_minutes: 20,
        },
      });
      setActiveExam(exam);
      setExamAnswers({});
      setExamResult(null);
      setViolationCount(0);
      setExamTerminated(false);
      setTerminatedMessage(null);
      pushToast(
        "success",
        "10 savollik test tayyor!",
        "Test davomida boshqa oynaga o‘tmaslikka e’tibor bering."
      );
    } catch (err) {
      pushToast(
        "error",
        "Test yaratishda xatolik",
        err instanceof Error ? err.message : undefined
      );
    } finally {
      setGeneratingExam(false);
    }
  };

  const handleSubmitExam = async () => {
    if (!activeExam) return;
    const answeredCount = Object.keys(examAnswers).length;
    if (answeredCount < activeExam.questions.length) {
      pushToast(
        "warning",
        "Barcha savollarga javob bering",
        `${answeredCount}/${activeExam.questions.length} ta savol belgilangan.`
      );
      return;
    }
    setSubmittingExam(true);
    try {
      const attempt = await apiRequest<ExamAttemptResponse>(
        `/api/v1/exams/${activeExam.id}/submit`,
        {
          method: "POST",
          body: { answers: examAnswers },
        }
      );
      setExamResult(attempt);
      await refreshProgress();
      pushToast(
        "success",
        `Natija: ${attempt.score_percent}% (${attempt.correct_count}/${attempt.total_questions})`,
        `+${attempt.xp_earned} XP qo‘shildi!`
      );
    } catch (err) {
      pushToast(
        "error",
        "Testni yakunlashda xatolik",
        err instanceof Error ? err.message : undefined
      );
    } finally {
      setSubmittingExam(false);
    }
  };

  const handleSubmitSpravka = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!user) return;
    setSubmittingSpravka(true);
    try {
      const created = await apiRequest<OnlineSpravka>("/api/v1/ai/online-spravka", {
        method: "POST",
        body: {
          student_id: user.role === "parent" ? Number(sprStudentId) : undefined,
          subject_id: sprSubjectId ? Number(sprSubjectId) : undefined,
          lesson_id: sprLessonId ? Number(sprLessonId) : undefined,
          absence_date: sprDate,
          reason: sprReason.trim(),
          document_reference: sprDocRef.trim(),
          missed_topic_override: sprTopicOverride.trim() || undefined,
        },
      });
      setSpravkas((prev) => [created, ...prev]);
      setSprReason("");
      setSprDocRef("");
      setSprTopicOverride("");
      pushToast(
        "success",
        "Onlayn spravka qabul qilindi!",
        "Davomat uzrli belgilandi va AI yordamchi qoldirilgan dars uchun 5 ta savol tayyorladi."
      );
    } catch (err) {
      pushToast(
        "error",
        "Spravka yuborishda xatolik",
        err instanceof Error ? err.message : undefined
      );
    } finally {
      setSubmittingSpravka(false);
    }
  };

  const setCatchUpChoice = (spravkaId: number, questionIdx: number, optionIdx: number) => {
    setQuizAnswers((prev) => {
      const current = prev[spravkaId] ? [...prev[spravkaId]] : [-1, -1, -1, -1, -1];
      current[questionIdx] = optionIdx;
      return { ...prev, [spravkaId]: current };
    });
  };

  const handleSubmitCatchUpQuiz = async (spravkaId: number) => {
    const answers = quizAnswers[spravkaId];
    if (!answers || answers.length !== 5 || answers.some((v) => v < 0)) {
      pushToast("warning", "Barcha 5 ta savolga javob tanlang");
      return;
    }
    setSubmittingQuizId(spravkaId);
    try {
      const graded = await apiRequest<CatchUpQuiz>(
        `/api/v1/ai/online-spravka/${spravkaId}/complete-quiz`,
        {
          method: "POST",
          body: { answers },
        }
      );
      setSpravkas((prev) =>
        prev.map((sp) =>
          sp.id === spravkaId
            ? { ...sp, status: "completed", catchup_quiz: graded }
            : sp
        )
      );
      await refreshProgress();
      pushToast(
        "success",
        `Mavzu o‘zlashtirildi: ${graded.score_percent}%!`,
        "Qoldirilgan dars bo‘yicha topshiriq muvaffaqiyatli yakunlandi."
      );
    } catch (err) {
      pushToast(
        "error",
        "Topshiriqni tekshirishda xatolik",
        err instanceof Error ? err.message : undefined
      );
    } finally {
      setSubmittingQuizId(null);
    }
  };

  if (!user) return null;

  const canCreateNotesTest =
    user.role === "student" || user.role === "teacher" || user.role === "director";
  const canSubmitSpravka = user.role === "student" || user.role === "parent";

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-extrabold tracking-tight text-slate-900">
          AI Darsxona va Onlayn Spravka
        </h1>
        <p className="mt-1 text-sm text-slate-500">
          Konspektdan 10 ta aqlli test tuzish, halol test nazorati va qoldirilgan darslarni o‘zlashtirish
        </p>
      </div>

      {/* Tabs */}
      <div className="flex flex-wrap gap-2 rounded-2xl border border-slate-200/80 bg-white/80 p-1.5 shadow-sm">
        {canCreateNotesTest ? (
          <button
            type="button"
            onClick={() => setTab("notes")}
            className={`inline-flex items-center gap-2 rounded-xl px-4 py-2.5 text-sm font-bold transition ${
              tab === "notes"
                ? "bg-indigo-600 text-white shadow-sm"
                : "text-slate-600 hover:bg-slate-100"
            }`}
          >
            <BrainCircuit className="h-4 w-4" />
            Konspekt → 10 ta test
          </button>
        ) : null}
        <button
          type="button"
          onClick={() => setTab("spravka")}
          className={`inline-flex items-center gap-2 rounded-xl px-4 py-2.5 text-sm font-bold transition ${
            tab === "spravka"
              ? "bg-indigo-600 text-white shadow-sm"
              : "text-slate-600 hover:bg-slate-100"
          }`}
        >
          <FileCheck2 className="h-4 w-4" />
          Onlayn spravka va AI yordamchi
        </button>
      </div>

      {loadingInit ? (
        <div className="flex items-center justify-center rounded-3xl border border-slate-200 bg-white py-20">
          <Loader2 className="h-7 w-7 animate-spin text-indigo-600" />
        </div>
      ) : null}

      {/* TAB 1: NOTES TO TEST + ANTI-CHEAT */}
      {!loadingInit && tab === "notes" && canCreateNotesTest ? (
        <div className="space-y-6">
          {!activeExam ? (
            <form
              onSubmit={handleGenerateTest}
              className="rounded-3xl border border-slate-200/80 bg-white p-6 sm:p-8 shadow-glass space-y-5"
            >
              <div className="flex items-start justify-between gap-4">
                <div>
                  <span className="inline-flex items-center gap-1.5 rounded-full bg-indigo-50 px-3 py-1 text-xs font-bold text-indigo-700">
                    <Sparkles className="h-3.5 w-3.5" />
                    Aqlli test generatori
                  </span>
                  <h2 className="mt-2 text-lg font-extrabold text-slate-900">
                    Dars konspektingizni kiriting — 10 ta test darhol tayyor bo‘ladi
                  </h2>
                </div>
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label className="text-xs font-bold text-slate-600">Fan</label>
                  <select
                    value={noteSubjectId}
                    onChange={(e) => setNoteSubjectId(e.target.value)}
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
                  <label className="text-xs font-bold text-slate-600">Mavzu nomi</label>
                  <input
                    type="text"
                    required
                    minLength={3}
                    value={noteTitle}
                    onChange={(e) => setNoteTitle(e.target.value)}
                    placeholder="Masalan: Pifagor teoremasi va uchburchaklar"
                    className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm"
                  />
                </div>
              </div>

              <div>
                <label className="text-xs font-bold text-slate-600">
                  Dars konspekti matni (kamida 30 belgi)
                </label>
                <textarea
                  rows={6}
                  required
                  minLength={30}
                  value={noteText}
                  onChange={(e) => setNoteText(e.target.value)}
                  placeholder="Darsda yozgan asosiy ta’riflar, formulalar va faktlarni shu yerga yozing..."
                  className="mt-1 w-full rounded-2xl border border-slate-200 bg-slate-50 p-4 text-sm leading-6 outline-none focus:border-indigo-500 focus:bg-white"
                />
              </div>

              <div>
                <label className="text-xs font-bold text-slate-600">
                  Daftar rasmi havolasi (ixtiyoriy)
                </label>
                <input
                  type="url"
                  value={noteImageUrl}
                  onChange={(e) => setNoteImageUrl(e.target.value)}
                  placeholder="https://..."
                  className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm"
                />
              </div>

              <button
                type="submit"
                disabled={generatingExam}
                className="inline-flex items-center gap-2 rounded-2xl bg-gradient-to-r from-indigo-600 to-violet-600 px-6 py-3.5 text-sm font-extrabold text-white shadow-glow transition hover:opacity-95 disabled:opacity-60"
              >
                {generatingExam ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    Test tuzilmoqda...
                  </>
                ) : (
                  <>
                    <BrainCircuit className="h-4 w-4" />
                    10 ta test yaratish va boshlash
                  </>
                )}
              </button>
            </form>
          ) : (
            <div className="space-y-5">
              {/* Anti-Cheat Status Bar */}
              <div
                className={`flex flex-wrap items-center justify-between gap-3 rounded-3xl border p-5 shadow-sm ${
                  examTerminated
                    ? "border-rose-300 bg-rose-50 text-rose-900"
                    : violationCount > 0
                    ? "border-amber-300 bg-amber-50 text-amber-900"
                    : "border-emerald-200 bg-emerald-50/70 text-emerald-900"
                }`}
              >
                <div className="flex items-center gap-3">
                  {examTerminated ? (
                    <Lock className="h-6 w-6 text-rose-600 shrink-0" />
                  ) : (
                    <ShieldAlert
                      className={`h-6 w-6 shrink-0 ${
                        violationCount > 0 ? "text-amber-600" : "text-emerald-600"
                      }`}
                    />
                  )}
                  <div>
                    <p className="text-sm font-extrabold">
                      {activeExam.title} · Halol test nazorati (AI Anti-Cheat)
                    </p>
                    <p className="text-xs opacity-85">
                      {examTerminated
                        ? terminatedMessage
                        : `Boshqa oynaga o‘tish yoki nusxalash qayd etiladi. Chegara: ${violationCount} / ${activeExam.max_violations}`}
                    </p>
                  </div>
                </div>

                <button
                  type="button"
                  onClick={() => {
                    setActiveExam(null);
                    setExamResult(null);
                    setExamTerminated(false);
                  }}
                  className="rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-xs font-bold text-slate-700 hover:bg-slate-50"
                >
                  Yangi konspekt kiritish
                </button>
              </div>

              {/* Exam Result Card */}
              {examResult ? (
                <div className="rounded-3xl border border-emerald-200 bg-gradient-to-br from-emerald-50 via-white to-white p-6 shadow-glass">
                  <div className="flex flex-wrap items-center justify-between gap-4">
                    <div className="flex items-center gap-3">
                      <CheckCircle2 className="h-9 w-9 text-emerald-600" />
                      <div>
                        <h3 className="text-xl font-extrabold text-slate-900">
                          Test yakunlandi: {examResult.score_percent}%
                        </h3>
                        <p className="text-sm text-slate-600">
                          To‘g‘ri javoblar: {examResult.correct_count} / {examResult.total_questions} ·
                          Tavsiya etilgan baho: <strong>{examResult.grade_equivalent}</strong> ·{" "}
                          <strong className="text-amber-700">+{examResult.xp_earned} XP</strong>
                        </p>
                      </div>
                    </div>
                  </div>
                </div>
              ) : null}

              {/* Exam Questions */}
              {examTerminated ? (
                <div className="rounded-3xl border border-rose-200 bg-white p-8 text-center shadow-glass">
                  <AlertTriangle className="mx-auto h-12 w-12 text-rose-600" />
                  <h3 className="mt-3 text-xl font-extrabold text-rose-900">
                    Imtihon AI Anti-Cheat tomonidan bloklandi
                  </h3>
                  <p className="mx-auto mt-2 max-w-lg text-sm text-slate-600">
                    Test davomida {violationCount} marta chetga chiqish aniqlandi. Holat bazaga yozildi
                    va fan o‘qituvchingizga ogohlantirish yuborildi.
                  </p>
                </div>
              ) : (
                <div className="space-y-4">
                  {activeExam.questions.map((q) => (
                    <div
                      key={q.id}
                      className="rounded-3xl border border-slate-200/80 bg-white p-5 shadow-glass select-none"
                    >
                      <p className="text-sm font-extrabold text-slate-900">
                        {q.question_index}. {q.question_text}
                      </p>
                      <div className="mt-3 grid gap-2 sm:grid-cols-2">
                        {q.options.map((opt, idx) => {
                          const selected = examAnswers[String(q.id)] === idx;
                          return (
                            <button
                              key={idx}
                              type="button"
                              disabled={Boolean(examResult) || user.role !== "student"}
                              onClick={() =>
                                setExamAnswers((prev) => ({ ...prev, [String(q.id)]: idx }))
                              }
                              className={`flex items-center gap-2.5 rounded-2xl border px-4 py-3 text-left text-sm font-semibold transition ${
                                selected
                                  ? "border-indigo-600 bg-indigo-50 text-indigo-900"
                                  : "border-slate-200 bg-slate-50/70 text-slate-700 hover:border-indigo-300 hover:bg-white"
                              }`}
                            >
                              <span
                                className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-lg text-xs font-extrabold ${
                                  selected
                                    ? "bg-indigo-600 text-white"
                                    : "bg-slate-200 text-slate-600"
                                }`}
                              >
                                {String.fromCharCode(65 + idx)}
                              </span>
                              <span>{opt}</span>
                            </button>
                          );
                        })}
                      </div>
                    </div>
                  ))}

                  {user.role === "student" && !examResult ? (
                    <div className="flex items-center justify-between rounded-3xl border border-slate-200 bg-white p-5 shadow-glass">
                      <p className="text-sm font-bold text-slate-700">
                        Belgilangan savollar: {Object.keys(examAnswers).length} /{" "}
                        {activeExam.questions.length}
                      </p>
                      <button
                        type="button"
                        disabled={submittingExam}
                        onClick={handleSubmitExam}
                        className="inline-flex items-center gap-2 rounded-2xl bg-emerald-600 px-6 py-3 text-sm font-extrabold text-white shadow transition hover:bg-emerald-700 disabled:opacity-50"
                      >
                        {submittingExam ? (
                          <Loader2 className="h-4 w-4 animate-spin" />
                        ) : (
                          <Send className="h-4 w-4" />
                        )}
                        Testni yakunlash va tekshirish
                      </button>
                    </div>
                  ) : null}
                </div>
              )}
            </div>
          )}
        </div>
      ) : null}

      {/* TAB 2: ONLINE SPRAVKA + AI TUTOR */}
      {!loadingInit && tab === "spravka" ? (
        <div className="grid gap-6 lg:grid-cols-12">
          {canSubmitSpravka ? (
            <form
              onSubmit={handleSubmitSpravka}
              className="lg:col-span-5 space-y-4 rounded-3xl border border-slate-200 bg-white p-6 shadow-glass h-fit"
            >
              <div className="flex items-center gap-2">
                <FileText className="h-5 w-5 text-indigo-600" />
                <h2 className="text-base font-extrabold text-slate-900">
                  Onlayn spravka yuborish
                </h2>
              </div>
              <p className="text-xs text-slate-500">
                Spravka yuborilganda davomat uzrli belgilanadi va AI yordamchi qoldirilgan mavzuni
                qisqa konspekt hamda 5 ta savol bilan tayyorlab beradi.
              </p>

              {user.role === "parent" ? (
                <div>
                  <label className="text-xs font-bold text-slate-600">Farzandingiz</label>
                  <select
                    required
                    value={sprStudentId}
                    onChange={(e) => setSprStudentId(e.target.value)}
                    className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm font-semibold"
                  >
                    {user.linked_student_ids.map((sid) => (
                      <option key={sid} value={sid}>
                        {linkedChildren[sid] || `Farzand #${sid}`}
                      </option>
                    ))}
                  </select>
                </div>
              ) : null}

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="text-xs font-bold text-slate-600">Qoldirilgan sana</label>
                  <input
                    type="date"
                    required
                    value={sprDate}
                    onChange={(e) => setSprDate(e.target.value)}
                    className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-sm font-semibold"
                  />
                </div>
                <div>
                  <label className="text-xs font-bold text-slate-600">Fan</label>
                  <select
                    value={sprSubjectId}
                    onChange={(e) => setSprSubjectId(e.target.value)}
                    className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-sm font-semibold"
                  >
                    {subjects.map((s) => (
                      <option key={s.id} value={s.id}>
                        {s.name}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div>
                <label className="text-xs font-bold text-slate-600">
                  Qoldirilgan dars (ixtiyoriy)
                </label>
                <select
                  value={sprLessonId}
                  onChange={(e) => setSprLessonId(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm font-semibold"
                >
                  <option value="">Mavzuni qo‘lda kiritish</option>
                  {lessons.map((l) => (
                    <option key={l.id} value={l.id}>
                      {formatDateUz(l.lesson_date)} · {l.topic}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="text-xs font-bold text-slate-600">
                  Mavzu nomi (ixtiyoriy)
                </label>
                <input
                  type="text"
                  value={sprTopicOverride}
                  onChange={(e) => setSprTopicOverride(e.target.value)}
                  placeholder="Masalan: Nyutonning ikkinchi qonuni"
                  className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm"
                />
              </div>

              <div>
                <label className="text-xs font-bold text-slate-600">
                  Tibbiy ma’lumotnoma / hujjat raqami
                </label>
                <input
                  type="text"
                  required
                  minLength={3}
                  value={sprDocRef}
                  onChange={(e) => setSprDocRef(e.target.value)}
                  placeholder="Masalan: MED-2026-0412 (14-poliklinika)"
                  className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm"
                />
              </div>

              <div>
                <label className="text-xs font-bold text-slate-600">Dars qoldirish sababi</label>
                <textarea
                  rows={3}
                  required
                  minLength={5}
                  value={sprReason}
                  onChange={(e) => setSprReason(e.target.value)}
                  placeholder="Shifokor ko‘rigi yoki davolanish sababini yozing..."
                  className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm"
                />
              </div>

              <button
                type="submit"
                disabled={submittingSpravka}
                className="w-full rounded-xl bg-indigo-600 py-3 text-sm font-bold text-white shadow hover:bg-indigo-700 disabled:opacity-50"
              >
                {submittingSpravka
                  ? "Spravka va AI konspekt tayyorlanmoqda..."
                  : "Spravkani yuborish"}
              </button>
            </form>
          ) : null}

          <div className={`${canSubmitSpravka ? "lg:col-span-7" : "lg:col-span-12"} space-y-5`}>
            {spravkas.length === 0 ? (
              <EmptyState
                icon={<BookOpenCheck className="h-6 w-6" />}
                title="Hozircha onlayn spravkalar yo‘q"
                description="Spravka yuborilganda qoldirilgan darsning qisqacha konspekti va 5 ta test shu yerda ochiladi."
              />
            ) : (
              spravkas.map((sp) => (
                <div
                  key={sp.id}
                  className="rounded-3xl border border-slate-200/80 bg-white p-6 shadow-glass space-y-4"
                >
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <p className="text-sm font-extrabold text-slate-900">
                        {formatDateUz(sp.absence_date)} · {sp.document_reference}
                      </p>
                      <p className="mt-1 text-xs text-slate-600">{sp.reason}</p>
                    </div>
                    <span
                      className={`rounded-full px-3 py-1 text-xs font-bold ${
                        sp.status === "completed"
                          ? "bg-emerald-100 text-emerald-800"
                          : "bg-indigo-100 text-indigo-800"
                      }`}
                    >
                      {SPRAVKA_STATUS_LABELS[sp.status]}
                    </span>
                  </div>

                  {/* AI Catch-up Summary */}
                  <div className="rounded-2xl border border-indigo-100 bg-indigo-50/50 p-4">
                    <p className="text-xs font-extrabold uppercase tracking-wide text-indigo-700">
                      AI Yordamchi — Qoldirilgan dars konspekti
                    </p>
                    <p className="mt-2 whitespace-pre-line text-sm leading-6 text-slate-700">
                      {sp.catchup_summary}
                    </p>
                  </div>

                  {/* 5 Comprehension Questions */}
                  {sp.catchup_quiz ? (
                    <div className="space-y-3 border-t border-slate-100 pt-4">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <h3 className="text-sm font-extrabold text-slate-900">
                          Mustahkamlash savollari ({sp.catchup_quiz.topic})
                        </h3>
                        {sp.catchup_quiz.is_completed ? (
                          <span className="rounded-full bg-emerald-100 px-3 py-1 text-xs font-extrabold text-emerald-800">
                            Yakunlandi: {sp.catchup_quiz.score_percent}%
                          </span>
                        ) : null}
                      </div>

                      {sp.catchup_quiz.questions.map((q, qIdx) => {
                        const selected = quizAnswers[sp.id]?.[qIdx] ?? -1;
                        return (
                          <div
                            key={q.question_index}
                            className="rounded-2xl border border-slate-100 bg-slate-50/70 p-4"
                          >
                            <p className="text-xs font-bold text-slate-900">
                              {q.question_index}. {q.question_text}
                            </p>
                            <div className="mt-2 grid gap-1.5 sm:grid-cols-2">
                              {q.options.map((opt, optIdx) => {
                                const isCorrect =
                                  sp.catchup_quiz?.is_completed &&
                                  q.correct_option_index === optIdx;
                                const isPicked = selected === optIdx;
                                return (
                                  <button
                                    key={optIdx}
                                    type="button"
                                    disabled={
                                      sp.catchup_quiz?.is_completed ||
                                      user.role !== "student"
                                    }
                                    onClick={() => setCatchUpChoice(sp.id, qIdx, optIdx)}
                                    className={`rounded-xl border px-3 py-2 text-left text-xs font-semibold transition ${
                                      isCorrect
                                        ? "border-emerald-500 bg-emerald-50 text-emerald-900"
                                        : isPicked
                                        ? "border-indigo-600 bg-indigo-50 text-indigo-900"
                                        : "border-slate-200 bg-white text-slate-700 hover:border-indigo-300"
                                    }`}
                                  >
                                    {opt}
                                  </button>
                                );
                              })}
                            </div>
                            {sp.catchup_quiz?.is_completed && q.explanation ? (
                              <p className="mt-2 text-[11px] font-medium text-emerald-700">
                                Izoh: {q.explanation}
                              </p>
                            ) : null}
                          </div>
                        );
                      })}

                      {user.role === "student" && !sp.catchup_quiz.is_completed ? (
                        <button
                          type="button"
                          disabled={submittingQuizId === sp.id}
                          onClick={() => handleSubmitCatchUpQuiz(sp.id)}
                          className="inline-flex items-center gap-2 rounded-xl bg-emerald-600 px-5 py-2.5 text-xs font-extrabold text-white shadow hover:bg-emerald-700 disabled:opacity-50"
                        >
                          {submittingQuizId === sp.id ? (
                            <Loader2 className="h-4 w-4 animate-spin" />
                          ) : (
                            <CheckCircle2 className="h-4 w-4" />
                          )}
                          5 ta savolni topshirish
                        </button>
                      ) : null}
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
