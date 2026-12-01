"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  AlertOctagon,
  Award,
  Crown,
  Flame,
  Loader2,
  ShoppingBag,
  Sparkles,
  Star,
  TrendingDown,
  TrendingUp,
  Trophy,
} from "lucide-react";
import { useAuth } from "@/components/providers/AuthProvider";
import { useToast } from "@/components/providers/ToastProvider";
import { ConfirmModal } from "@/components/ui/ConfirmModal";
import { EmptyState } from "@/components/ui/EmptyState";
import { StatCard } from "@/components/ui/StatCard";
import { apiRequest } from "@/lib/api";
import { formatDateTimeUz, GRADE_TYPE_LABELS } from "@/lib/format";
import type {
  ClassGroup,
  ClassLeaderboard,
  Grade,
  ShopPurchase,
  StarTransaction,
  StarWallet,
  StudentProgress,
  Subject,
  User,
} from "@/lib/types";

const GRADE_BOOST_COST = 20;

export default function GamificationPage() {
  const { user, progress, refreshProgress } = useAuth();
  const { pushToast } = useToast();

  const [loading, setLoading] = useState(true);
  const [classes, setClasses] = useState<ClassGroup[]>([]);
  const [selectedClassId, setSelectedClassId] = useState("");
  const [classStudents, setClassStudents] = useState<User[]>([]);
  const [subjects, setSubjects] = useState<Subject[]>([]);

  const [wallet, setWallet] = useState<StarWallet | null>(null);
  const [viewedProgress, setViewedProgress] = useState<StudentProgress | null>(null);
  const [leaderboard, setLeaderboard] = useState<ClassLeaderboard | null>(null);
  const [grades, setGrades] = useState<Grade[]>([]);

  // Teacher award / penalty form
  const [actionMode, setActionMode] = useState<"award" | "penalty">("award");
  const [targetStudentId, setTargetStudentId] = useState("");
  const [starAmount, setStarAmount] = useState("5");
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);

  // Confirm Star Shop purchase
  const [confirmGrade, setConfirmGrade] = useState<Grade | null>(null);

  const canManageStars = user?.role === "teacher" || user?.role === "director";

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
        (user.enrolled_class_ids[0]
          ? String(user.enrolled_class_ids[0])
          : clsRes[0]
          ? String(clsRes[0].id)
          : "");
      if (!selectedClassId && effectiveClassId) setSelectedClassId(effectiveClassId);

      if (effectiveClassId) {
        const [lbRes, stuRes] = await Promise.all([
          apiRequest<ClassLeaderboard>(
            `/api/v1/gamification/leaderboard/${effectiveClassId}`,
            { query: { notify: true } }
          ),
          apiRequest<User[]>(`/api/v1/classes/${effectiveClassId}/students`),
        ]);
        setLeaderboard(lbRes);
        setClassStudents(stuRes);
        setTargetStudentId((prev) =>
          stuRes.some((s) => String(s.id) === prev)
            ? prev
            : stuRes[0]
            ? String(stuRes[0].id)
            : ""
        );
      }

      const walletStudentId =
        user.role === "student"
          ? user.id
          : user.role === "parent" && user.linked_student_ids[0]
          ? user.linked_student_ids[0]
          : null;

      if (walletStudentId) {
        const [walletRes, progRes] = await Promise.all([
          apiRequest<StarWallet>(`/api/v1/gamification/wallet/${walletStudentId}`),
          apiRequest<StudentProgress>(`/api/v1/gamification/progress/${walletStudentId}`).catch(
            () => null
          ),
        ]);
        setWallet(walletRes);
        setViewedProgress(progRes);
      }

      if (user.role === "student") {
        const gradesRes = await apiRequest<Grade[]>("/api/v1/grades");
        setGrades(gradesRes);
      }
    } catch (err) {
      pushToast(
        "error",
        "Yulduzchalar ma’lumotini yuklashda xatolik",
        err instanceof Error ? err.message : undefined
      );
    } finally {
      setLoading(false);
    }
  }, [user, selectedClassId, pushToast]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const subjectMap: Record<number, string> = {};
  subjects.forEach((s) => {
    subjectMap[s.id] = s.name;
  });

  const handleStarAction = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!targetStudentId || !reason.trim()) {
      pushToast("warning", "O‘quvchi va sababni majburiy kiriting");
      return;
    }
    setBusy(true);
    try {
      const endpoint =
        actionMode === "award"
          ? "/api/v1/gamification/stars/award"
          : "/api/v1/gamification/stars/penalty";
      await apiRequest<StarTransaction>(endpoint, {
        method: "POST",
        body: {
          student_id: Number(targetStudentId),
          class_id: selectedClassId ? Number(selectedClassId) : undefined,
          amount: Number(starAmount),
          reason: reason.trim(),
        },
      });
      setReason("");
      pushToast(
        actionMode === "award" ? "success" : "warning",
        actionMode === "award"
          ? `+${starAmount} yulduzcha berildi!`
          : `-${starAmount} yulduzcha jarima yozildi`,
        "O‘quvchi va ota-onasiga xabarnoma yuborildi."
      );
      await loadData();
    } catch (err) {
      pushToast("error", "Amal bajarilmadi", err instanceof Error ? err.message : undefined);
    } finally {
      setBusy(false);
    }
  };

  const handleConfirmBuyGrade = async () => {
    if (!confirmGrade) return;
    setBusy(true);
    try {
      const purchase = await apiRequest<ShopPurchase>(
        "/api/v1/gamification/shop/buy-grade",
        {
          method: "POST",
          body: { grade_id: confirmGrade.id },
        }
      );
      pushToast(
        "success",
        `Baho yaxshilandi: ${purchase.previous_score} → ${purchase.new_score}!`,
        `Qolgan yulduzchalar: ${purchase.remaining_balance} ★`
      );
      setConfirmGrade(null);
      await refreshProgress();
      await loadData();
    } catch (err) {
      pushToast(
        "error",
        "Xarid amalga oshmadi",
        err instanceof Error ? err.message : undefined
      );
    } finally {
      setBusy(false);
    }
  };

  if (!user) return null;

  const eligibleShopGrades = grades.filter(
    (g) =>
      g.is_revealed &&
      !g.boosted_by_stars &&
      g.score !== null &&
      g.score >= 2 &&
      g.score < 5
  );

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-extrabold tracking-tight text-slate-900">
            Yulduzchalar, do‘kon va haftalik peshqadam
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Faollik uchun yulduzchalar, jarima hisobi, bahoni yaxshilash do‘koni va “Bronza maqomi”
          </p>
        </div>

        {classes.length > 0 ? (
          <select
            value={selectedClassId}
            onChange={(e) => {
              setSelectedClassId(e.target.value);
              setTargetStudentId("");
            }}
            className="rounded-2xl border border-slate-200 bg-white px-4 py-2.5 text-sm font-bold text-slate-800 shadow-sm outline-none"
          >
            {classes.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name} sinfi reytingi
              </option>
            ))}
          </select>
        ) : null}
      </div>

      {loading ? (
        <div className="flex items-center justify-center rounded-3xl border border-slate-200 bg-white py-20">
          <Loader2 className="h-7 w-7 animate-spin text-indigo-600" />
        </div>
      ) : (
        <>
          {/* Student/Parent Wallet KPIs */}
          {wallet ? (
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
              <StatCard
                label="Mavjud yulduzchalar"
                value={`${wallet.balance} ★`}
                sublabel={
                  wallet.has_bronze_status
                    ? "Haftalik Bronza maqomi faol!"
                    : `Jami to‘plangan: ${wallet.total_earned} ★`
                }
                icon={<Star className="h-5 w-5" />}
                accent="amber"
              />
              <StatCard
                label="Do‘konda sarflangan"
                value={`${wallet.total_spent} ★`}
                sublabel={`1 ta baho +1 = ${GRADE_BOOST_COST} ★`}
                icon={<ShoppingBag className="h-5 w-5" />}
                accent="indigo"
              />
              <StatCard
                label="Jami jarimalar"
                value={`${wallet.total_penalties} ★`}
                sublabel="Tartib va tayyorgarlik bo‘yicha"
                icon={<AlertOctagon className="h-5 w-5" />}
                accent="rose"
              />
              <StatCard
                label="XP va seriya"
                value={
                  (viewedProgress || progress)
                    ? `${(viewedProgress || progress)!.xp} XP`
                    : "0 XP"
                }
                sublabel={
                  (viewedProgress || progress)
                    ? `${(viewedProgress || progress)!.level}-daraja · ${(viewedProgress || progress)!.current_streak} kunlik seriya`
                    : "Faollik ko‘rsatkichi"
                }
                icon={<Flame className="h-5 w-5" />}
                accent="emerald"
              />
            </div>
          ) : null}

          <div className="grid gap-6 lg:grid-cols-12">
            {/* Left column: Teacher Award/Jarima OR Student Star Shop */}
            <div className="lg:col-span-5 space-y-6">
              {canManageStars ? (
                <form
                  onSubmit={handleStarAction}
                  className="rounded-3xl border border-slate-200 bg-white p-6 shadow-glass space-y-4"
                >
                  <div className="flex items-center justify-between">
                    <h2 className="text-base font-extrabold text-slate-900">
                      Yulduzcha berish yoki jarima
                    </h2>
                    <Sparkles className="h-5 w-5 text-amber-500" />
                  </div>

                  <div className="grid grid-cols-2 rounded-2xl bg-slate-100 p-1">
                    <button
                      type="button"
                      onClick={() => setActionMode("award")}
                      className={`inline-flex items-center justify-center gap-1.5 rounded-xl py-2 text-xs font-extrabold transition ${
                        actionMode === "award"
                          ? "bg-emerald-600 text-white shadow-sm"
                          : "text-slate-600"
                      }`}
                    >
                      <TrendingUp className="h-3.5 w-3.5" />
                      Rag‘bat (+★)
                    </button>
                    <button
                      type="button"
                      onClick={() => setActionMode("penalty")}
                      className={`inline-flex items-center justify-center gap-1.5 rounded-xl py-2 text-xs font-extrabold transition ${
                        actionMode === "penalty"
                          ? "bg-rose-600 text-white shadow-sm"
                          : "text-slate-600"
                      }`}
                    >
                      <TrendingDown className="h-3.5 w-3.5" />
                      Jarima (-★)
                    </button>
                  </div>

                  <div>
                    <label className="text-xs font-bold text-slate-600">O‘quvchi</label>
                    <select
                      required
                      value={targetStudentId}
                      onChange={(e) => setTargetStudentId(e.target.value)}
                      className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm font-semibold"
                    >
                      {classStudents.map((s) => (
                        <option key={s.id} value={s.id}>
                          {s.full_name}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div>
                    <label className="text-xs font-bold text-slate-600">
                      Yulduzchalar miqdori (1–50)
                    </label>
                    <div className="mt-1.5 grid grid-cols-4 gap-2">
                      {["3", "5", "10", "15"].map((val) => (
                        <button
                          key={val}
                          type="button"
                          onClick={() => setStarAmount(val)}
                          className={`rounded-xl py-2 text-xs font-extrabold ${
                            starAmount === val
                              ? actionMode === "award"
                                ? "bg-emerald-600 text-white"
                                : "bg-rose-600 text-white"
                              : "bg-slate-100 text-slate-700 hover:bg-slate-200"
                          }`}
                        >
                          {actionMode === "award" ? `+${val}` : `-${val}`} ★
                        </button>
                      ))}
                    </div>
                    <input
                      type="number"
                      min={1}
                      max={50}
                      required
                      value={starAmount}
                      onChange={(e) => setStarAmount(e.target.value)}
                      className="mt-2 w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2 text-sm font-bold"
                    />
                  </div>

                  <div>
                    <label className="text-xs font-bold text-slate-600">
                      Sabab (majburiy)
                    </label>
                    <textarea
                      rows={3}
                      required
                      minLength={3}
                      value={reason}
                      onChange={(e) => setReason(e.target.value)}
                      placeholder={
                        actionMode === "award"
                          ? "Masalan: Doskada murakkab masalani to‘g‘ri yechdi"
                          : "Masalan: Darsga tayyorlanmasdan keldi yoki daftarini unutdi"
                      }
                      className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm"
                    />
                  </div>

                  <button
                    type="submit"
                    disabled={busy}
                    className={`w-full rounded-xl py-3 text-sm font-bold text-white shadow transition disabled:opacity-50 ${
                      actionMode === "award"
                        ? "bg-emerald-600 hover:bg-emerald-700"
                        : "bg-rose-600 hover:bg-rose-700"
                    }`}
                  >
                    {busy
                      ? "Bajarilmoqda..."
                      : actionMode === "award"
                      ? `+${starAmount} yulduzcha berish`
                      : `-${starAmount} yulduzcha jarima yozish`}
                  </button>
                </form>
              ) : null}

              {/* Student Star Shop */}
              {user.role === "student" ? (
                <div className="rounded-3xl border border-amber-200/80 bg-gradient-to-br from-amber-50/70 via-white to-white p-6 shadow-glass">
                  <div className="flex items-center justify-between gap-2">
                    <div>
                      <h2 className="text-base font-extrabold text-slate-900">
                        Yulduzchalar do‘koni
                      </h2>
                      <p className="text-xs text-slate-500">
                        {GRADE_BOOST_COST} ★ evaziga mos bahoni +1 ballga (5 gacha) ko‘taring
                      </p>
                    </div>
                    <ShoppingBag className="h-5 w-5 text-amber-600" />
                  </div>

                  <div className="mt-4 space-y-3">
                    {eligibleShopGrades.length === 0 ? (
                      <p className="rounded-2xl bg-slate-50 p-4 text-xs text-slate-500">
                        Hozircha do‘kon orqali yaxshilash mumkin bo‘lgan baho (2–4 oralig‘ida va avval yaxshilanmagan) topilmadi.
                      </p>
                    ) : (
                      eligibleShopGrades.map((grade) => {
                        const canAfford = (wallet?.balance ?? 0) >= GRADE_BOOST_COST;
                        return (
                          <div
                            key={grade.id}
                            className="flex items-center justify-between gap-3 rounded-2xl border border-amber-200/70 bg-white p-4"
                          >
                            <div className="min-w-0">
                              <p className="truncate text-sm font-bold text-slate-900">
                                {subjectMap[grade.subject_id] || `Fan #${grade.subject_id}`}
                              </p>
                              <p className="text-xs text-slate-500">
                                {GRADE_TYPE_LABELS[grade.grade_type]} · Hozirgi baho:{" "}
                                <strong className="text-slate-900">{grade.score}</strong> →{" "}
                                <strong className="text-emerald-700">
                                  {Math.min(5, (grade.score ?? 0) + 1)}
                                </strong>
                              </p>
                            </div>
                            <button
                              type="button"
                              disabled={!canAfford || busy}
                              onClick={() => setConfirmGrade(grade)}
                              className="shrink-0 rounded-xl bg-amber-500 px-3.5 py-2 text-xs font-extrabold text-white shadow-sm transition hover:bg-amber-600 disabled:bg-slate-200 disabled:text-slate-500"
                            >
                              {GRADE_BOOST_COST} ★ sarflash
                            </button>
                          </div>
                        );
                      })
                    )}
                  </div>
                </div>
              ) : null}

              {/* Wallet History */}
              {wallet ? (
                <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-glass">
                  <h2 className="text-base font-extrabold text-slate-900">
                    Yulduzchalar tarixi
                  </h2>
                  <div className="mt-4 space-y-2.5 max-h-[380px] overflow-y-auto pr-1">
                    {wallet.recent_transactions.length === 0 ? (
                      <p className="text-xs text-slate-500">Hozircha harakatlar yo‘q.</p>
                    ) : (
                      wallet.recent_transactions.map((tx) => (
                        <div
                          key={tx.id}
                          className="flex items-start justify-between gap-3 rounded-2xl border border-slate-100 bg-slate-50/70 p-3.5"
                        >
                          <div className="min-w-0">
                            <p className="text-xs font-bold text-slate-900">{tx.reason}</p>
                            <p className="mt-1 text-[11px] text-slate-400">
                              {formatDateTimeUz(tx.created_at)}
                            </p>
                          </div>
                          <span
                            className={`shrink-0 rounded-xl px-2.5 py-1 text-xs font-extrabold ${
                              tx.amount >= 0
                                ? "bg-emerald-100 text-emerald-800"
                                : "bg-rose-100 text-rose-800"
                            }`}
                          >
                            {tx.amount >= 0 ? `+${tx.amount}` : tx.amount} ★
                          </span>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              ) : null}
            </div>

            {/* Right column: Weekly Bronze Status Leaderboard */}
            <div className="lg:col-span-7 rounded-3xl border border-slate-200/80 bg-white p-6 shadow-glass h-fit">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2">
                    <Trophy className="h-5 w-5 text-amber-500" />
                    <h2 className="text-lg font-extrabold text-slate-900">
                      Haftalik peshqadamlar ({leaderboard?.class_name || "Sinf"})
                    </h2>
                  </div>
                  {leaderboard ? (
                    <p className="mt-0.5 text-xs text-slate-500">
                      Hafta oralig‘i: {leaderboard.week_start} – {leaderboard.week_end}
                    </p>
                  ) : null}
                </div>

                {leaderboard?.bronze_winner_name ? (
                  <div className="inline-flex items-center gap-2 rounded-2xl border border-amber-300 bg-amber-100/80 px-3.5 py-2">
                    <Crown className="h-4 w-4 text-amber-700" />
                    <span className="text-xs font-extrabold text-amber-900">
                      Bronza maqomi: {leaderboard.bronze_winner_name}
                    </span>
                  </div>
                ) : null}
              </div>

              <div className="mt-5 space-y-3">
                {!leaderboard || leaderboard.entries.length === 0 ? (
                  <EmptyState
                    icon={<Award className="h-6 w-6" />}
                    title="Reyting ma’lumotlari yo‘q"
                    description="Tanlangan sinfda faol o‘quvchilar topilmadi."
                  />
                ) : (
                  leaderboard.entries.map((entry) => (
                    <div
                      key={entry.student_id}
                      className={`flex flex-wrap items-center justify-between gap-4 rounded-2xl border p-4 transition ${
                        entry.bronze_status
                          ? "border-amber-300 bg-gradient-to-r from-amber-50 via-orange-50/60 to-white shadow-sm"
                          : "border-slate-100 bg-slate-50/70"
                      }`}
                    >
                      <div className="flex items-center gap-3.5 min-w-0">
                        <div
                          className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-2xl text-sm font-extrabold ${
                            entry.rank === 1
                              ? "bg-amber-500 text-white shadow"
                              : entry.rank === 2
                              ? "bg-slate-700 text-white"
                              : entry.rank === 3
                              ? "bg-orange-700 text-white"
                              : "bg-slate-200 text-slate-700"
                          }`}
                        >
                          #{entry.rank}
                        </div>
                        <div className="min-w-0">
                          <div className="flex items-center gap-2">
                            <p className="truncate text-sm font-extrabold text-slate-900">
                              {entry.student_name}
                            </p>
                            {entry.bronze_status ? (
                              <span className="inline-flex items-center gap-1 rounded-full bg-amber-500 px-2.5 py-0.5 text-[10px] font-extrabold text-white">
                                <Crown className="h-3 w-3" />
                                Bronza
                              </span>
                            ) : null}
                          </div>
                          <p className="mt-0.5 text-xs text-slate-500">
                            Jami balans: {entry.total_balance} ★ · {entry.xp} XP ·{" "}
                            {entry.current_streak} kun seriya
                          </p>
                        </div>
                      </div>

                      <div className="text-right">
                        <p className="text-lg font-extrabold text-amber-700">
                          {entry.weekly_stars} ★
                        </p>
                        <p className="text-[11px] font-semibold text-slate-400">
                          haftalik natija
                        </p>
                      </div>
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>
        </>
      )}

      <ConfirmModal
        open={Boolean(confirmGrade)}
        title="Bahoni yulduzchalar bilan yaxshilash"
        description={
          confirmGrade
            ? `${GRADE_BOOST_COST} ta yulduzcha evaziga bahoyingiz ${confirmGrade.score} dan ${Math.min(
                5,
                (confirmGrade.score ?? 0) + 1
              )} ga ko‘tariladi. Tasdiqlaysizmi?`
            : ""
        }
        confirmLabel="Ha, yaxshilash"
        loading={busy}
        onConfirm={handleConfirmBuyGrade}
        onCancel={() => setConfirmGrade(null)}
      />
    </div>
  );
}
