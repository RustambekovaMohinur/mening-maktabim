"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import {
  Award,
  Eye,
  Gift,
  Loader2,
  Lock,
  PlusCircle,
  Sparkles,
  Star,
} from "lucide-react";
import { useAuth } from "@/components/providers/AuthProvider";
import { useToast } from "@/components/providers/ToastProvider";
import { EmptyState } from "@/components/ui/EmptyState";
import { apiRequest } from "@/lib/api";
import { formatDateTimeUz, GRADE_TYPE_LABELS } from "@/lib/format";
import type { ClassGroup, Grade, GradeType, Subject, User } from "@/lib/types";

export default function GradesPage() {
  const { user, refreshProgress } = useAuth();
  const { pushToast } = useToast();

  const [loading, setLoading] = useState(true);
  const [grades, setGrades] = useState<Grade[]>([]);
  const [classes, setClasses] = useState<ClassGroup[]>([]);
  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [students, setStudents] = useState<User[]>([]);

  const [selectedClassId, setSelectedClassId] = useState<string>("");
  const [filterSubjectId, setFilterSubjectId] = useState<string>("");
  const [revealingId, setRevealingId] = useState<number | null>(null);

  // Teacher/Director create grade form
  const [formStudentId, setFormStudentId] = useState("");
  const [formSubjectId, setFormSubjectId] = useState("");
  const [formGradeType, setFormGradeType] = useState<GradeType>("lesson");
  const [formScore, setFormScore] = useState("5");
  const [formQuarter, setFormQuarter] = useState("2");
  const [formComment, setFormComment] = useState("");
  const [formIsMystery, setFormIsMystery] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  const canGrade = user?.role === "teacher" || user?.role === "director";

  const loadGrades = useCallback(async () => {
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
        selectedClassId || (clsRes[0] ? String(clsRes[0].id) : "");
      if (!selectedClassId && effectiveClassId) setSelectedClassId(effectiveClassId);
      if (subjRes[0]) setFormSubjectId((prev) => prev || String(subjRes[0].id));

      const gradeQuery: Record<string, number> = {};
      if (canGrade && effectiveClassId) gradeQuery.class_id = Number(effectiveClassId);
      if (filterSubjectId) gradeQuery.subject_id = Number(filterSubjectId);

      const gradesRes = await apiRequest<Grade[]>("/api/v1/grades", {
        query: gradeQuery,
      });
      setGrades(gradesRes);

      if (canGrade && effectiveClassId) {
        const stuRes = await apiRequest<User[]>(
          `/api/v1/classes/${effectiveClassId}/students`
        );
        setStudents(stuRes);
        setFormStudentId((prev) =>
          stuRes.some((s) => String(s.id) === prev)
            ? prev
            : stuRes[0]
            ? String(stuRes[0].id)
            : ""
        );
      }
    } catch (err) {
      pushToast(
        "error",
        "Baholarni yuklashda xatolik",
        err instanceof Error ? err.message : undefined
      );
    } finally {
      setLoading(false);
    }
  }, [user, selectedClassId, filterSubjectId, canGrade, pushToast]);

  useEffect(() => {
    loadGrades();
  }, [loadGrades]);

  const subjectMap = useMemo(() => {
    const map: Record<number, string> = {};
    subjects.forEach((s) => {
      map[s.id] = s.name;
    });
    return map;
  }, [subjects]);

  const studentMap = useMemo(() => {
    const map: Record<number, string> = {};
    students.forEach((s) => {
      map[s.id] = s.full_name;
    });
    return map;
  }, [students]);

  const handleRevealMystery = async (gradeId: number) => {
    setRevealingId(gradeId);
    try {
      const revealed = await apiRequest<Grade>(
        `/api/v1/gamification/grades/${gradeId}/reveal`,
        { method: "POST" }
      );
      setGrades((prev) => prev.map((g) => (g.id === gradeId ? revealed : g)));
      await refreshProgress();
      pushToast(
        "success",
        `Sirli baho ochildi: ${revealed.score}!`,
        revealed.comment || "+10 XP qo‘shildi!"
      );
    } catch (err) {
      pushToast(
        "error",
        "Sirli bahoni ochishda xatolik",
        err instanceof Error ? err.message : undefined
      );
    } finally {
      setRevealingId(null);
    }
  };

  const handleCreateGrade = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedClassId || !formStudentId || !formSubjectId) {
      pushToast("warning", "Sinf, o‘quvchi va fanni tanlang");
      return;
    }
    setSubmitting(true);
    try {
      await apiRequest<Grade>("/api/v1/grades", {
        method: "POST",
        body: {
          student_id: Number(formStudentId),
          class_id: Number(selectedClassId),
          subject_id: Number(formSubjectId),
          grade_type: formGradeType,
          score: Number(formScore),
          quarter: formQuarter ? Number(formQuarter) : undefined,
          comment: formComment.trim() || undefined,
          is_mystery: formIsMystery,
        },
      });
      setFormComment("");
      setFormIsMystery(false);
      pushToast(
        "success",
        formIsMystery ? "Sirli baho qo‘yildi!" : "Baho jurnalga kiritildi!",
        formIsMystery
          ? "O‘quvchi uni o‘z kabinetida sirli kartani bosib ochadi."
          : "O‘quvchi va ota-onaga bildirishnoma yuborildi."
      );
      await loadGrades();
    } catch (err) {
      pushToast(
        "error",
        "Baho qo‘yishda xatolik",
        err instanceof Error ? err.message : undefined
      );
    } finally {
      setSubmitting(false);
    }
  };

  if (!user) return null;

  const hiddenMysteryGrades = grades.filter((g) => g.is_mystery && !g.is_revealed);
  const visibleGrades = grades.filter((g) => !(g.is_mystery && !g.is_revealed));

  const scoreTone = (score: number | null) => {
    if (score === null) return "bg-violet-100 text-violet-800";
    if (score >= 4.5) return "bg-emerald-100 text-emerald-800";
    if (score >= 3.5) return "bg-sky-100 text-sky-800";
    if (score >= 2.5) return "bg-amber-100 text-amber-800";
    return "bg-rose-100 text-rose-800";
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-extrabold tracking-tight text-slate-900">
            Elektron jurnal va baholar
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Dars, nazorat, imtihon va chorak baholari hamda yopiq “Sirli baho”lar
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          {canGrade && classes.length > 0 ? (
            <select
              value={selectedClassId}
              onChange={(e) => {
                setSelectedClassId(e.target.value);
                setFormStudentId("");
              }}
              className="rounded-2xl border border-slate-200 bg-white px-4 py-2.5 text-sm font-bold text-slate-800 shadow-sm outline-none"
            >
              {classes.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name} sinfi
                </option>
              ))}
            </select>
          ) : null}

          <select
            value={filterSubjectId}
            onChange={(e) => setFilterSubjectId(e.target.value)}
            className="rounded-2xl border border-slate-200 bg-white px-4 py-2.5 text-sm font-bold text-slate-800 shadow-sm outline-none"
          >
            <option value="">Barcha fanlar</option>
            {subjects.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name}
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Mystery Grade ('Sirli Baho') Spotlight */}
      {hiddenMysteryGrades.length > 0 ? (
        <div className="space-y-3">
          <div className="flex items-center gap-2">
            <Sparkles className="h-5 w-5 text-violet-600" />
            <h2 className="text-lg font-extrabold text-slate-900">
              Sizni kutayotgan “Sirli baho”lar ({hiddenMysteryGrades.length})
            </h2>
          </div>

          <div className="grid gap-4 md:grid-cols-2">
            {hiddenMysteryGrades.map((grade) => (
              <div
                key={grade.id}
                className="relative overflow-hidden rounded-3xl mystery-shimmer animate-shimmer p-6 text-white shadow-glow"
              >
                <div className="flex items-start justify-between gap-4">
                  <div>
                    <span className="inline-flex items-center gap-1.5 rounded-full bg-white/20 px-3 py-1 text-xs font-bold backdrop-blur-sm">
                      <Gift className="h-3.5 w-3.5 text-amber-300" />
                      Sirli baho · {GRADE_TYPE_LABELS[grade.grade_type]}
                    </span>
                    <h3 className="mt-3 text-xl font-extrabold">
                      {subjectMap[grade.subject_id] || `Fan #${grade.subject_id}`}
                    </h3>
                    <p className="mt-1.5 text-sm text-indigo-100">
                      {user.role === "student"
                        ? "Ustozingiz sizga maxsus sirli baho qo‘ydi! Ochish tugmasini bosib baho va izohni bilib oling."
                        : "O‘quvchi hali ushbu sirli bahoni ochmagan."}
                    </p>
                    <p className="mt-2 text-xs text-indigo-200">
                      Qo‘yilgan sana: {formatDateTimeUz(grade.graded_at)}
                    </p>
                  </div>

                  <div className="flex h-16 w-16 shrink-0 items-center justify-center rounded-2xl bg-white/15 backdrop-blur-md animate-float">
                    <Lock className="h-8 w-8 text-amber-300" />
                  </div>
                </div>

                {user.role === "student" ? (
                  <button
                    type="button"
                    disabled={revealingId === grade.id}
                    onClick={() => handleRevealMystery(grade.id)}
                    className="mt-5 inline-flex items-center gap-2 rounded-2xl bg-white px-5 py-2.5 text-sm font-extrabold text-indigo-700 shadow-lg transition hover:bg-amber-50 disabled:opacity-60"
                  >
                    {revealingId === grade.id ? (
                      <Loader2 className="h-4 w-4 animate-spin" />
                    ) : (
                      <Eye className="h-4 w-4" />
                    )}
                    Sirli bahoni ochish (+10 XP)
                  </button>
                ) : null}
              </div>
            ))}
          </div>
        </div>
      ) : null}

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Teacher/Director Add Grade Form */}
        {canGrade ? (
          <form
            onSubmit={handleCreateGrade}
            className="lg:col-span-4 space-y-4 rounded-3xl border border-slate-200 bg-white p-6 shadow-glass h-fit"
          >
            <div className="flex items-center gap-2">
              <PlusCircle className="h-5 w-5 text-indigo-600" />
              <h2 className="text-base font-extrabold text-slate-900">Yangi baho qo‘yish</h2>
            </div>

            <div>
              <label className="text-xs font-bold text-slate-600">O‘quvchi</label>
              <select
                required
                value={formStudentId}
                onChange={(e) => setFormStudentId(e.target.value)}
                className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm font-semibold"
              >
                {students.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.full_name}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="text-xs font-bold text-slate-600">Fan</label>
              <select
                required
                value={formSubjectId}
                onChange={(e) => setFormSubjectId(e.target.value)}
                className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm font-semibold"
              >
                {subjects.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </select>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="text-xs font-bold text-slate-600">Baho turi</label>
                <select
                  value={formGradeType}
                  onChange={(e) => setFormGradeType(e.target.value as GradeType)}
                  className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-sm font-semibold"
                >
                  <option value="lesson">Dars bahosi</option>
                  <option value="control">Nazorat ishi</option>
                  <option value="exam">Imtihon</option>
                  <option value="quarter">Choraklik</option>
                </select>
              </div>
              <div>
                <label className="text-xs font-bold text-slate-600">Chorak (1–4)</label>
                <select
                  value={formQuarter}
                  onChange={(e) => setFormQuarter(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-sm font-semibold"
                >
                  <option value="1">1-chorak</option>
                  <option value="2">2-chorak</option>
                  <option value="3">3-chorak</option>
                  <option value="4">4-chorak</option>
                </select>
              </div>
            </div>

            <div>
              <label className="text-xs font-bold text-slate-600">Baho (2 dan 5 gacha)</label>
              <div className="mt-1.5 grid grid-cols-4 gap-2">
                {["2", "3", "4", "5"].map((val) => (
                  <button
                    key={val}
                    type="button"
                    onClick={() => setFormScore(val)}
                    className={`rounded-xl py-2.5 text-sm font-extrabold transition ${
                      formScore === val
                        ? "bg-indigo-600 text-white shadow-sm"
                        : "bg-slate-100 text-slate-700 hover:bg-slate-200"
                    }`}
                  >
                    {val}
                  </button>
                ))}
              </div>
            </div>

            <div>
              <label className="text-xs font-bold text-slate-600">Ustoz izohi</label>
              <textarea
                rows={2}
                value={formComment}
                onChange={(e) => setFormComment(e.target.value)}
                placeholder="Masalan: A’lo javob berdingiz!"
                className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm"
              />
            </div>

            <label className="flex cursor-pointer items-center justify-between rounded-2xl border border-violet-200 bg-violet-50/70 p-3.5">
              <div>
                <p className="text-xs font-extrabold text-violet-900">“Sirli baho” sifatida yuborish</p>
                <p className="text-[11px] text-violet-700">
                  O‘quvchi ochmaguncha baho va izoh yashirin turadi
                </p>
              </div>
              <input
                type="checkbox"
                checked={formIsMystery}
                onChange={(e) => setFormIsMystery(e.target.checked)}
                className="h-5 w-5 rounded accent-violet-600"
              />
            </label>

            <button
              type="submit"
              disabled={submitting}
              className="w-full rounded-xl bg-indigo-600 py-3 text-sm font-bold text-white shadow hover:bg-indigo-700 disabled:opacity-50"
            >
              {submitting ? "Saqlanmoqda..." : "Bahoni saqlash"}
            </button>
          </form>
        ) : null}

        {/* Grades List */}
        <div className={`${canGrade ? "lg:col-span-8" : "lg:col-span-12"} space-y-3`}>
          {loading ? (
            <div className="flex items-center justify-center rounded-3xl border border-slate-200 bg-white py-20">
              <Loader2 className="h-7 w-7 animate-spin text-indigo-600" />
            </div>
          ) : visibleGrades.length === 0 ? (
            <EmptyState
              icon={<Award className="h-6 w-6" />}
              title="Baholar topilmadi"
              description="Tanlangan filtr bo‘yicha jurnalda hozircha baholar mavjud emas."
            />
          ) : (
            visibleGrades.map((grade) => (
              <div
                key={grade.id}
                className="flex flex-col justify-between gap-4 rounded-3xl border border-slate-200/80 bg-white p-5 shadow-glass sm:flex-row sm:items-center"
              >
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="rounded-full bg-indigo-50 px-3 py-1 text-xs font-bold text-indigo-700">
                      {subjectMap[grade.subject_id] || `Fan #${grade.subject_id}`}
                    </span>
                    <span className="rounded-full bg-slate-100 px-2.5 py-1 text-[11px] font-bold text-slate-700">
                      {GRADE_TYPE_LABELS[grade.grade_type]}
                      {grade.quarter ? ` · ${grade.quarter}-chorak` : ""}
                    </span>
                    {grade.is_mystery ? (
                      <span className="inline-flex items-center gap-1 rounded-full bg-violet-100 px-2.5 py-1 text-[11px] font-bold text-violet-800">
                        <Sparkles className="h-3 w-3" />
                        Sirli baho (ochilgan)
                      </span>
                    ) : null}
                    {grade.boosted_by_stars ? (
                      <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-2.5 py-1 text-[11px] font-bold text-amber-800">
                        <Star className="h-3 w-3" />
                        Do‘kon orqali yaxshilangan ({grade.original_score} → {grade.score})
                      </span>
                    ) : null}
                  </div>

                  {canGrade ? (
                    <p className="mt-2 text-sm font-extrabold text-slate-900">
                      {studentMap[grade.student_id] || `O‘quvchi #${grade.student_id}`}
                    </p>
                  ) : null}

                  <p className="mt-1.5 text-sm text-slate-600">
                    {grade.comment || "Izoh kiritilmagan"}
                  </p>
                  <p className="mt-1 text-xs text-slate-400">
                    {formatDateTimeUz(grade.graded_at)}
                  </p>
                </div>

                <div
                  className={`flex h-16 w-16 shrink-0 flex-col items-center justify-center rounded-2xl font-extrabold ${scoreTone(
                    grade.score
                  )}`}
                >
                  <span className="text-2xl leading-none">{grade.score ?? "?"}</span>
                  <span className="mt-0.5 text-[10px] font-bold uppercase opacity-75">baho</span>
                </div>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
}
