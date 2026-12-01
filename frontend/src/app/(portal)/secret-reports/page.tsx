"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  CheckCircle2,
  Loader2,
  LockKeyhole,
  Send,
  ShieldCheck,
  ShieldOff,
} from "lucide-react";
import { useAuth } from "@/components/providers/AuthProvider";
import { useToast } from "@/components/providers/ToastProvider";
import { EmptyState } from "@/components/ui/EmptyState";
import { apiRequest } from "@/lib/api";
import {
  formatDateTimeUz,
  SECRET_CATEGORY_LABELS,
  SECRET_STATUS_LABELS,
} from "@/lib/format";
import type {
  SecretReportAck,
  SecretReportCategory,
  SecretReportDirector,
  SecretReportStatus,
} from "@/lib/types";

export default function SecretReportsPage() {
  const { user } = useAuth();
  const { pushToast } = useToast();

  // Student submit state
  const [category, setCategory] = useState<SecretReportCategory>("safety");
  const [subjectTitle, setSubjectTitle] = useState("");
  const [content, setContent] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [lastAck, setLastAck] = useState<SecretReportAck | null>(null);

  // Director inbox state
  const [loading, setLoading] = useState(false);
  const [reports, setReports] = useState<SecretReportDirector[]>([]);
  const [statusFilter, setStatusFilter] = useState<string>("");
  const [draftResponses, setDraftResponses] = useState<Record<number, string>>({});
  const [draftStatuses, setDraftStatuses] = useState<Record<number, SecretReportStatus>>({});
  const [savingId, setSavingId] = useState<number | null>(null);

  const loadDirectorReports = useCallback(async () => {
    if (!user || user.role !== "director") return;
    setLoading(true);
    try {
      const data = await apiRequest<SecretReportDirector[]>(
        "/api/v1/management/secret-reports",
        { query: statusFilter ? { status_filter: statusFilter } : {} }
      );
      setReports(data);
    } catch (err) {
      pushToast(
        "error",
        "Maxfiy arizalarni yuklashda xatolik",
        err instanceof Error ? err.message : undefined
      );
    } finally {
      setLoading(false);
    }
  }, [user, statusFilter, pushToast]);

  useEffect(() => {
    loadDirectorReports();
  }, [loadDirectorReports]);

  const handleStudentSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (content.trim().length < 10) {
      pushToast("warning", "Murojaat matni kamida 10 ta belgidan iborat bo‘lsin");
      return;
    }
    setSubmitting(true);
    try {
      const ack = await apiRequest<SecretReportAck>(
        "/api/v1/management/secret-reports",
        {
          method: "POST",
          body: {
            category,
            subject_title: subjectTitle.trim(),
            content: content.trim(),
          },
        }
      );
      setLastAck(ack);
      setSubjectTitle("");
      setContent("");
      pushToast(
        "success",
        "Maxfiy arizangiz yuborildi!",
        `Kod raqami: ${ack.masked_sender_ref}. Shaxsingiz to‘liq sir saqlanadi.`
      );
    } catch (err) {
      pushToast(
        "error",
        "Ariza yuborishda xatolik",
        err instanceof Error ? err.message : undefined
      );
    } finally {
      setSubmitting(false);
    }
  };

  const handleDirectorUpdate = async (report: SecretReportDirector) => {
    const nextStatus = draftStatuses[report.id] || report.status;
    const nextResponse =
      draftResponses[report.id] !== undefined
        ? draftResponses[report.id]
        : report.director_response || "";

    setSavingId(report.id);
    try {
      const updated = await apiRequest<SecretReportDirector>(
        `/api/v1/management/secret-reports/${report.id}`,
        {
          method: "PATCH",
          body: {
            status: nextStatus,
            director_response: nextResponse.trim() || undefined,
          },
        }
      );
      setReports((prev) => prev.map((r) => (r.id === report.id ? updated : r)));
      pushToast("success", "Murojaat holati yangilandi", SECRET_STATUS_LABELS[updated.status]);
    } catch (err) {
      pushToast(
        "error",
        "Saqlashda xatolik",
        err instanceof Error ? err.message : undefined
      );
    } finally {
      setSavingId(null);
    }
  };

  if (!user) return null;

  if (user.role === "teacher" || user.role === "parent") {
    return (
      <div className="mx-auto max-w-2xl py-10">
        <EmptyState
          icon={<ShieldOff className="h-7 w-7 text-rose-500" />}
          title="Maxfiy ariza bo‘limi yopiq"
          description="O‘quvchilarning shaxsini to‘liq himoya qilish maqsadida maxfiy murojaatlarni faqat maktab direktori ko‘ra oladi."
        />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-extrabold tracking-tight text-slate-900">
          Maxfiy ariza
        </h1>
        <p className="mt-1 text-sm text-slate-500">
          {user.role === "student"
            ? "Maktabdagi har qanday muammo yoki taklifni shaxsingiz sir saqlangan holda to‘g‘ridan-to‘g‘ri direktorga yuboring"
            : "Faqat maktab direktori uchun ochiq bo‘lgan anonim murojaatlar qutisi"}
        </p>
      </div>

      {user.role === "student" ? (
        <div className="mx-auto max-w-2xl space-y-5">
          <div className="flex items-start gap-3 rounded-3xl border border-emerald-200 bg-emerald-50/80 p-5 text-emerald-900">
            <ShieldCheck className="mt-0.5 h-6 w-6 shrink-0 text-emerald-600" />
            <div className="text-sm leading-6">
              <p className="font-extrabold">100% maxfiylik kafolati</p>
              <p className="mt-0.5 text-xs text-emerald-800">
                Sizning ism-familiyangiz va sinfingiz murojaatga biriktirilmaydi. O‘qituvchilar,
                ota-onalar yoki boshqa o‘quvchilar bu murojaatni ko‘ra olmaydi — uni faqat maktab direktori o‘qiydi.
              </p>
            </div>
          </div>

          {lastAck ? (
            <div className="rounded-3xl border border-indigo-200 bg-indigo-50/70 p-5">
              <div className="flex items-center gap-2 text-indigo-800">
                <CheckCircle2 className="h-5 w-5" />
                <p className="text-sm font-extrabold">{lastAck.message}</p>
              </div>
              <p className="mt-2 text-xs text-indigo-900">
                Anonim murojaat kodi:{" "}
                <span className="rounded-lg bg-white px-2.5 py-1 font-mono font-extrabold">
                  {lastAck.masked_sender_ref}
                </span>
              </p>
            </div>
          ) : null}

          <form
            onSubmit={handleStudentSubmit}
            className="rounded-3xl border border-slate-200 bg-white p-6 sm:p-8 shadow-glass space-y-4"
          >
            <div>
              <label className="text-xs font-bold text-slate-600">Murojaat yo‘nalishi</label>
              <select
                value={category}
                onChange={(e) => setCategory(e.target.value as SecretReportCategory)}
                className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm font-semibold"
              >
                {(Object.keys(SECRET_CATEGORY_LABELS) as SecretReportCategory[]).map((key) => (
                  <option key={key} value={key}>
                    {SECRET_CATEGORY_LABELS[key]}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="text-xs font-bold text-slate-600">Qisqa sarlavha</label>
              <input
                type="text"
                required
                minLength={3}
                value={subjectTitle}
                onChange={(e) => setSubjectTitle(e.target.value)}
                placeholder="Masalan: Maktab hovlisidagi yoritish yoki muomala masalasi"
                className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm"
              />
            </div>

            <div>
              <label className="text-xs font-bold text-slate-600">
                Batafsil bayon (kamida 10 belgi)
              </label>
              <textarea
                rows={5}
                required
                minLength={10}
                value={content}
                onChange={(e) => setContent(e.target.value)}
                placeholder="Vaziyatni xotirjam va aniq tasvirlab bering..."
                className="mt-1 w-full rounded-2xl border border-slate-200 bg-slate-50 p-4 text-sm leading-6 outline-none focus:border-indigo-500 focus:bg-white"
              />
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="inline-flex w-full items-center justify-center gap-2 rounded-2xl bg-indigo-600 py-3.5 text-sm font-extrabold text-white shadow hover:bg-indigo-700 disabled:opacity-50"
            >
              {submitting ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Send className="h-4 w-4" />
              )}
              Direktorga maxfiy yuborish
            </button>
          </form>
        </div>
      ) : (
        /* DIRECTOR CONFIDENTIAL INBOX */
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap gap-2">
              {[
                { id: "", label: "Barchasi" },
                { id: "new", label: "Yangi" },
                { id: "under_review", label: "O‘rganilmoqda" },
                { id: "resolved", label: "Hal qilindi" },
                { id: "archived", label: "Arxiv" },
              ].map((item) => (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => setStatusFilter(item.id)}
                  className={`rounded-xl px-3.5 py-2 text-xs font-bold transition ${
                    statusFilter === item.id
                      ? "bg-indigo-600 text-white"
                      : "border border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
                  }`}
                >
                  {item.label}
                </button>
              ))}
            </div>
            <p className="text-xs font-bold text-slate-500">
              Jami murojaatlar: {reports.length}
            </p>
          </div>

          {loading ? (
            <div className="flex items-center justify-center rounded-3xl border border-slate-200 bg-white py-20">
              <Loader2 className="h-7 w-7 animate-spin text-indigo-600" />
            </div>
          ) : reports.length === 0 ? (
            <EmptyState
              icon={<LockKeyhole className="h-6 w-6" />}
              title="Maxfiy arizalar topilmadi"
              description="Tanlangan holat bo‘yicha anonim murojaatlar mavjud emas."
            />
          ) : (
            <div className="space-y-4">
              {reports.map((rep) => (
                <div
                  key={rep.id}
                  className="rounded-3xl border border-slate-200/80 bg-white p-6 shadow-glass space-y-4"
                >
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="rounded-lg bg-slate-900 px-2.5 py-1 font-mono text-xs font-bold text-white">
                          {rep.masked_sender_ref}
                        </span>
                        <span className="rounded-full bg-indigo-50 px-3 py-1 text-xs font-bold text-indigo-700">
                          {SECRET_CATEGORY_LABELS[rep.category]}
                        </span>
                        <span className="text-xs text-slate-400">
                          {formatDateTimeUz(rep.created_at)}
                        </span>
                      </div>
                      <h3 className="mt-2.5 text-base font-extrabold text-slate-900">
                        {rep.subject_title}
                      </h3>
                    </div>

                    <span
                      className={`rounded-full px-3 py-1 text-xs font-extrabold ${
                        rep.status === "new"
                          ? "bg-rose-100 text-rose-800"
                          : rep.status === "under_review"
                          ? "bg-amber-100 text-amber-800"
                          : rep.status === "resolved"
                          ? "bg-emerald-100 text-emerald-800"
                          : "bg-slate-100 text-slate-700"
                      }`}
                    >
                      {SECRET_STATUS_LABELS[rep.status]}
                    </span>
                  </div>

                  <p className="rounded-2xl bg-slate-50 p-4 text-sm leading-6 text-slate-700">
                    {rep.content}
                  </p>

                  <div className="grid gap-3 border-t border-slate-100 pt-4 sm:grid-cols-12">
                    <select
                      value={draftStatuses[rep.id] ?? rep.status}
                      onChange={(e) =>
                        setDraftStatuses((prev) => ({
                          ...prev,
                          [rep.id]: e.target.value as SecretReportStatus,
                        }))
                      }
                      className="sm:col-span-3 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-bold"
                    >
                      <option value="new">Yangi murojaat</option>
                      <option value="under_review">O‘rganilmoqda</option>
                      <option value="resolved">Hal qilindi</option>
                      <option value="archived">Arxivlangan</option>
                    </select>
                    <input
                      type="text"
                      placeholder="Direktor chora-tadbiri yoki ichki izoh..."
                      value={draftResponses[rep.id] ?? rep.director_response ?? ""}
                      onChange={(e) =>
                        setDraftResponses((prev) => ({ ...prev, [rep.id]: e.target.value }))
                      }
                      className="sm:col-span-7 rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2 text-xs"
                    />
                    <button
                      type="button"
                      disabled={savingId === rep.id}
                      onClick={() => handleDirectorUpdate(rep)}
                      className="sm:col-span-2 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-bold text-white hover:bg-indigo-700 disabled:opacity-50"
                    >
                      {savingId === rep.id ? "Saqlash..." : "Saqlash"}
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
