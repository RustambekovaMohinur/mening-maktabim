"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  Award,
  BarChart3,
  CheckCircle2,
  Download,
  FileSpreadsheet,
  Loader2,
  ShieldOff,
  Star,
  Users,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useAuth } from "@/components/providers/AuthProvider";
import { useToast } from "@/components/providers/ToastProvider";
import { EmptyState } from "@/components/ui/EmptyState";
import { StatCard } from "@/components/ui/StatCard";
import { apiDownloadCsv, apiRequest } from "@/lib/api";
import type { ClassGroup, OneClickReport } from "@/lib/types";

export default function OneClickReportsPage() {
  const { user } = useAuth();
  const { pushToast } = useToast();

  const [loading, setLoading] = useState(true);
  const [downloading, setDownloading] = useState(false);
  const [classes, setClasses] = useState<ClassGroup[]>([]);
  const [selectedClassId, setSelectedClassId] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [report, setReport] = useState<OneClickReport | null>(null);

  const canView = user?.role === "director" || user?.role === "teacher";

  const loadReport = useCallback(async () => {
    if (!user || !canView) return;
    setLoading(true);
    try {
      const [clsRes, repRes] = await Promise.all([
        apiRequest<ClassGroup[]>("/api/v1/classes"),
        apiRequest<OneClickReport>("/api/v1/management/reports/one-click", {
          query: {
            class_id: selectedClassId ? Number(selectedClassId) : undefined,
            date_from: dateFrom || undefined,
            date_to: dateTo || undefined,
            format: "json",
          },
        }),
      ]);
      setClasses(clsRes);
      setReport(repRes);
    } catch (err) {
      pushToast(
        "error",
        "Hisobotni yuklashda xatolik",
        err instanceof Error ? err.message : undefined
      );
    } finally {
      setLoading(false);
    }
  }, [user, canView, selectedClassId, dateFrom, dateTo, pushToast]);

  useEffect(() => {
    loadReport();
  }, [loadReport]);

  const handleDownloadCsv = async () => {
    setDownloading(true);
    try {
      await apiDownloadCsv(
        "/api/v1/management/reports/one-click",
        {
          class_id: selectedClassId ? Number(selectedClassId) : undefined,
          date_from: dateFrom || undefined,
          date_to: dateTo || undefined,
          format: "csv",
        },
        "mening_maktabim_hisobot.csv"
      );
      pushToast("success", "CSV hisobot yuklab olindi!");
    } catch (err) {
      pushToast(
        "error",
        "CSV yuklab olishda xatolik",
        err instanceof Error ? err.message : undefined
      );
    } finally {
      setDownloading(false);
    }
  };

  if (!user) return null;

  if (!canView) {
    return (
      <div className="mx-auto max-w-2xl py-10">
        <EmptyState
          icon={<ShieldOff className="h-7 w-7 text-rose-500" />}
          title="Bu bo‘lim faqat ustozlar va direktor uchun"
          description="Maktab va sinflar bo‘yicha umumiy hisobotlarni faqat o‘qituvchi hamda maktab direktori ko‘ra oladi."
        />
      </div>
    );
  }

  const chartData = (report?.students || []).map((row) => ({
    name: row.student_name.split(" ").slice(0, 2).join(" "),
    davomat: row.attendance_rate_percent,
    test: row.average_exam_score ?? 0,
    ragbat: row.stars_awarded,
    jarima: row.stars_penalties,
  }));

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-center">
        <div>
          <h1 className="text-2xl font-extrabold tracking-tight text-slate-900">
            1 tugmali tahliliy hisobot
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            {report
              ? `${report.school_name}${report.class_name ? ` · ${report.class_name}` : " · Barcha sinflar"}`
              : "Davomat, baholar, yulduzchalar, test natijalari va spravkalar jamlanmasi"}
          </p>
        </div>

        <button
          type="button"
          disabled={downloading || loading}
          onClick={handleDownloadCsv}
          className="inline-flex items-center justify-center gap-2 rounded-2xl bg-gradient-to-r from-emerald-600 to-teal-600 px-5 py-3 text-sm font-extrabold text-white shadow transition hover:opacity-95 disabled:opacity-50"
        >
          {downloading ? (
            <Loader2 className="h-4 w-4 animate-spin" />
          ) : (
            <Download className="h-4 w-4" />
          )}
          Excel / CSV yuklab olish
        </button>
      </div>

      {/* Filters */}
      <div className="grid gap-3 rounded-3xl border border-slate-200/80 bg-white p-4 shadow-sm sm:grid-cols-4">
        <div>
          <label className="text-[11px] font-bold uppercase text-slate-500">Sinf</label>
          <select
            value={selectedClassId}
            onChange={(e) => setSelectedClassId(e.target.value)}
            className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm font-bold"
          >
            <option value="">Barcha sinflar</option>
            {classes.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="text-[11px] font-bold uppercase text-slate-500">Boshlanish sanasi</label>
          <input
            type="date"
            value={dateFrom}
            onChange={(e) => setDateFrom(e.target.value)}
            className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm font-semibold"
          />
        </div>
        <div>
          <label className="text-[11px] font-bold uppercase text-slate-500">Tugash sanasi</label>
          <input
            type="date"
            value={dateTo}
            onChange={(e) => setDateTo(e.target.value)}
            className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm font-semibold"
          />
        </div>
        <div className="flex items-end">
          <button
            type="button"
            onClick={() => {
              setSelectedClassId("");
              setDateFrom("");
              setDateTo("");
            }}
            className="w-full rounded-xl border border-slate-200 bg-white py-2.5 text-xs font-bold text-slate-700 hover:bg-slate-50"
          >
            Filtrlarni tozalash
          </button>
        </div>
      </div>

      {loading ? (
        <div className="flex items-center justify-center rounded-3xl border border-slate-200 bg-white py-20">
          <Loader2 className="h-7 w-7 animate-spin text-indigo-600" />
        </div>
      ) : !report ? (
        <EmptyState
          icon={<BarChart3 className="h-6 w-6" />}
          title="Hisobot ma’lumoti topilmadi"
          description="Sanalar oralig‘ini yoki sinf filtrini o‘zgartirib ko‘ring."
        />
      ) : (
        <>
          {/* Summary KPI Cards */}
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard
              label="Jami o‘quvchilar"
              value={report.total_students}
              sublabel={`Faol spravkalar: ${report.active_spravkas_count}`}
              icon={<Users className="h-5 w-5" />}
              accent="indigo"
            />
            <StatCard
              label="Umumiy davomat"
              value={`${report.overall_attendance_rate_percent}%`}
              sublabel="Keldi + uzrli spravkalar ulushi"
              icon={<CheckCircle2 className="h-5 w-5" />}
              accent="emerald"
            />
            <StatCard
              label="O‘rtacha baho / Test"
              value={report.overall_average_grade ?? "—"}
              sublabel={
                report.average_exam_score_percent !== null
                  ? `O‘rtacha test: ${report.average_exam_score_percent}% (${report.total_exam_attempts} ta)`
                  : `Test urinishlari: ${report.total_exam_attempts}`
              }
              icon={<Award className="h-5 w-5" />}
              accent="amber"
            />
            <StatCard
              label="Yulduzlar / Anti-Cheat"
              value={`+${report.total_stars_awarded} / -${report.total_stars_penalties}`}
              sublabel={`Test qoidabuzarliklari: ${report.total_anticheat_incidents}`}
              icon={
                report.total_anticheat_incidents > 0 ? (
                  <AlertTriangle className="h-5 w-5" />
                ) : (
                  <Star className="h-5 w-5" />
                )
              }
              accent="rose"
            />
          </div>

          {/* Interactive Recharts Charts */}
          {chartData.length > 0 ? (
            <div className="grid gap-6 lg:grid-cols-2">
              <div className="rounded-3xl border border-slate-200/80 bg-white p-6 shadow-glass">
                <h2 className="text-base font-extrabold text-slate-900">
                  Davomat (%) va Test natijalari (%)
                </h2>
                <p className="text-xs text-slate-500">O‘quvchilar kesimida real ko‘rsatkichlar</p>
                <div className="mt-4 h-72 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={chartData} margin={{ top: 10, right: 12, left: -16, bottom: 0 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="name" tick={{ fontSize: 11, fill: "#475569" }} />
                      <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: "#475569" }} />
                      <Tooltip />
                      <Legend wrapperStyle={{ fontSize: "12px" }} />
                      <Bar dataKey="davomat" name="Davomat (%)" fill="#10b981" radius={[8, 8, 0, 0]} />
                      <Bar dataKey="test" name="Test o‘rtacha (%)" fill="#4f46e5" radius={[8, 8, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>

              <div className="rounded-3xl border border-slate-200/80 bg-white p-6 shadow-glass">
                <h2 className="text-base font-extrabold text-slate-900">
                  Yulduzchalar va jarimalar taqqoslamasi
                </h2>
                <p className="text-xs text-slate-500">Rag‘batlantirish va jarima harakatlari</p>
                <div className="mt-4 h-72 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={chartData} margin={{ top: 10, right: 12, left: -16, bottom: 0 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="name" tick={{ fontSize: 11, fill: "#475569" }} />
                      <YAxis tick={{ fontSize: 11, fill: "#475569" }} />
                      <Tooltip />
                      <Legend wrapperStyle={{ fontSize: "12px" }} />
                      <Bar dataKey="ragbat" name="Rag‘bat (+★)" fill="#f59e0b" radius={[8, 8, 0, 0]} />
                      <Bar dataKey="jarima" name="Jarima (-★)" fill="#ef4444" radius={[8, 8, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
            </div>
          ) : null}

          {/* Detailed Table */}
          <div className="overflow-hidden rounded-3xl border border-slate-200/80 bg-white shadow-glass">
            <div className="flex items-center justify-between border-b border-slate-100 px-6 py-4">
              <div className="flex items-center gap-2">
                <FileSpreadsheet className="h-5 w-5 text-indigo-600" />
                <h2 className="text-base font-extrabold text-slate-900">
                  O‘quvchilar kesimida batafsil jadval
                </h2>
              </div>
              <span className="text-xs font-semibold text-slate-400">
                {report.students.length} ta yozuv
              </span>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="bg-slate-50 text-xs font-bold uppercase text-slate-500">
                  <tr>
                    <th className="px-5 py-3.5">O‘quvchi</th>
                    <th className="px-4 py-3.5">Sinf</th>
                    <th className="px-4 py-3.5">Davomat</th>
                    <th className="px-4 py-3.5">O‘rtacha baho</th>
                    <th className="px-4 py-3.5">Yulduzlar</th>
                    <th className="px-4 py-3.5">Test</th>
                    <th className="px-4 py-3.5">Anti-Cheat</th>
                    <th className="px-4 py-3.5">Spravka</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {report.students.map((row) => (
                    <tr key={row.student_id} className="hover:bg-slate-50/70">
                      <td className="px-5 py-3.5 font-bold text-slate-900">
                        {row.student_name}
                      </td>
                      <td className="px-4 py-3.5 text-xs font-semibold text-slate-600">
                        {row.class_name || "—"}
                      </td>
                      <td className="px-4 py-3.5">
                        <span className="rounded-full bg-emerald-50 px-2.5 py-1 text-xs font-bold text-emerald-700">
                          {row.attendance_rate_percent}%
                        </span>
                      </td>
                      <td className="px-4 py-3.5 font-extrabold text-indigo-700">
                        {row.average_grade ?? "—"}
                      </td>
                      <td className="px-4 py-3.5 text-xs font-bold text-amber-700">
                        {row.star_balance} ★ (+{row.stars_awarded} / -{row.stars_penalties})
                      </td>
                      <td className="px-4 py-3.5 text-xs font-semibold text-slate-700">
                        {row.average_exam_score !== null
                          ? `${row.average_exam_score}% (${row.exam_attempts})`
                          : `${row.exam_attempts} urinish`}
                      </td>
                      <td className="px-4 py-3.5">
                        <span
                          className={`rounded-full px-2.5 py-0.5 text-xs font-bold ${
                            row.anticheat_violations > 0
                              ? "bg-rose-100 text-rose-800"
                              : "bg-slate-100 text-slate-600"
                          }`}
                        >
                          {row.anticheat_violations}
                        </span>
                      </td>
                      <td className="px-4 py-3.5 text-xs font-bold text-slate-700">
                        {row.active_spravkas}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
