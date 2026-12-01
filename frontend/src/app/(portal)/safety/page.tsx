"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Compass,
  Loader2,
  MapPin,
  Navigation,
  Radio,
  ShieldAlert,
  ShieldCheck,
} from "lucide-react";
import { useAuth } from "@/components/providers/AuthProvider";
import { useToast } from "@/components/providers/ToastProvider";
import { ConfirmModal } from "@/components/ui/ConfirmModal";
import { EmptyState } from "@/components/ui/EmptyState";
import { apiRequest } from "@/lib/api";
import {
  ATTENDANCE_STATUS_LABELS,
  formatDateTimeUz,
  formatShortTime,
  RADAR_SAFETY_LABELS,
  RADAR_SCHEDULE_LABELS,
  SOS_STATUS_LABELS,
} from "@/lib/format";
import type {
  AttendanceLog,
  FreeTimeRadar,
  SOSAlert,
  SOSStatus,
  User,
} from "@/lib/types";

export default function SafetyPage() {
  const { user, refreshProgress } = useAuth();
  const { pushToast } = useToast();

  const [loading, setLoading] = useState(true);
  const [students, setStudents] = useState<User[]>([]);
  const [selectedStudentId, setSelectedStudentId] = useState<number | null>(null);
  const [studentNames, setStudentNames] = useState<Record<number, string>>({});

  const [radar, setRadar] = useState<FreeTimeRadar | null>(null);
  const [attendanceLogs, setAttendanceLogs] = useState<AttendanceLog[]>([]);
  const [sosAlerts, setSosAlerts] = useState<SOSAlert[]>([]);

  // GPS Check-in state
  const [latInput, setLatInput] = useState("41.311100");
  const [lonInput, setLonInput] = useState("69.240580");
  const [accuracyInput, setAccuracyInput] = useState("8");
  const [checkInNote, setCheckInNote] = useState("");
  const [geoLoading, setGeoLoading] = useState(false);
  const [checkingIn, setCheckingIn] = useState(false);
  const [lastCheckIn, setLastCheckIn] = useState<AttendanceLog | null>(null);

  // SOS state
  const [sosMessage, setSosMessage] = useState("Shoshilinch yordam kerak!");
  const [sosModalOpen, setSosModalOpen] = useState(false);
  const [sendingSos, setSendingSos] = useState(false);
  const [resolvingId, setResolvingId] = useState<number | null>(null);

  // 1. Resolve available students once per logged-in user
  useEffect(() => {
    if (!user) return;
    let active = true;

    (async () => {
      try {
        if (user.role === "student") {
          if (!active) return;
          setStudentNames({ [user.id]: user.full_name });
          setSelectedStudentId(user.id);
        } else if (user.role === "parent") {
          const profiles = await Promise.all(
            user.linked_student_ids.map((sid) =>
              apiRequest<User>(`/api/v1/users/${sid}`).catch(() => null)
            )
          );
          if (!active) return;
          const valid = profiles.filter((p): p is User => p !== null);
          const map: Record<number, string> = {};
          valid.forEach((p) => {
            map[p.id] = p.full_name;
          });
          setStudents(valid);
          setStudentNames(map);
          setSelectedStudentId(user.linked_student_ids[0] ?? null);
        } else {
          const stuList = await apiRequest<User[]>("/api/v1/users", {
            query: { role: "student" },
          });
          if (!active) return;
          const map: Record<number, string> = {};
          stuList.forEach((s) => {
            map[s.id] = s.full_name;
          });
          setStudents(stuList);
          setStudentNames(map);
          setSelectedStudentId(stuList[0]?.id ?? null);
        }
      } catch (err) {
        if (active) {
          pushToast(
            "error",
            "O‘quvchilar ro‘yxatini yuklashda xatolik",
            err instanceof Error ? err.message : undefined
          );
        }
      }
    })();

    return () => {
      active = false;
    };
  }, [user, pushToast]);

  // 2. Fetch radar, attendance logs, and SOS alerts for selectedStudentId
  const loadSafetyData = useCallback(
    async (studentIdOverride?: number | null) => {
      if (!user) return;
      const targetStudentId =
        studentIdOverride !== undefined ? studentIdOverride : selectedStudentId;
      setLoading(true);
      try {
        const [sosRes, radarRes, logsRes] = await Promise.all([
          apiRequest<SOSAlert[]>("/api/v1/safety/sos"),
          targetStudentId
            ? apiRequest<FreeTimeRadar>(`/api/v1/safety/radar/${targetStudentId}`).catch(
                () => null
              )
            : Promise.resolve(null),
          targetStudentId
            ? apiRequest<AttendanceLog[]>(`/api/v1/safety/attendance/${targetStudentId}`).catch(
                () => []
              )
            : Promise.resolve([]),
        ]);

        setSosAlerts(sosRes);
        setRadar(radarRes);
        setAttendanceLogs(logsRes);
      } catch (err) {
        pushToast(
          "error",
          "Xavfsizlik ma’lumotlarini yuklashda xatolik",
          err instanceof Error ? err.message : undefined
        );
      } finally {
        setLoading(false);
      }
    },
    [user, selectedStudentId, pushToast]
  );

  useEffect(() => {
    if (!user) return;
    if (selectedStudentId !== null || (user.role === "parent" && user.linked_student_ids.length === 0)) {
      void loadSafetyData(selectedStudentId);
    }
  }, [user, selectedStudentId, loadSafetyData]);

  const detectBrowserGps = () => {
    if (typeof window === "undefined" || !navigator.geolocation) {
      pushToast(
        "warning",
        "Brauzerda GPS topilmadi",
        "Koordinatalarni qo‘lda kiritib tekshirishingiz mumkin."
      );
      return;
    }
    setGeoLoading(true);
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setLatInput(pos.coords.latitude.toFixed(6));
        setLonInput(pos.coords.longitude.toFixed(6));
        setAccuracyInput(Math.round(pos.coords.accuracy).toString());
        setGeoLoading(false);
        pushToast("success", "Joylashuv aniqlandi", "Endi 'Men Keldim' tugmasini bosing.");
      },
      () => {
        setGeoLoading(false);
        pushToast(
          "warning",
          "GPS ruxsati berilmadi",
          "Quyidagi koordinata maydonlaridan foydalanib tekshirishingiz mumkin."
        );
      },
      { enableHighAccuracy: true, timeout: 8000 }
    );
  };

  const handleCheckIn = async (e: React.FormEvent) => {
    e.preventDefault();
    const lat = Number(latInput);
    const lon = Number(lonInput);
    if (Number.isNaN(lat) || Number.isNaN(lon)) {
      pushToast("warning", "Koordinatalar noto‘g‘ri kiritilgan");
      return;
    }
    setCheckingIn(true);
    try {
      const log = await apiRequest<AttendanceLog>("/api/v1/safety/check-in", {
        method: "POST",
        body: {
          latitude: lat,
          longitude: lon,
          accuracy_meters: accuracyInput ? Number(accuracyInput) : undefined,
          note: checkInNote.trim() || undefined,
        },
      });
      setLastCheckIn(log);
      setCheckInNote("");
      await refreshProgress();
      await loadSafetyData(user?.id);

      if (log.status === "present") {
        pushToast(
          "success",
          `Men Keldim qayd etildi (${log.distance_meters} m)!`,
          `Ota-onangizga xabar yuborildi (${log.parents_notified_count ?? 0}).`
        );
      } else {
        pushToast(
          "warning",
          `Hududdan tashqarida (${log.distance_meters} m)!`,
          `Maktab ruxsat etilgan radiusi: ${log.geofence_radius_meters ?? 150} m.`
        );
      }
    } catch (err) {
      pushToast(
        "error",
        "GPS belgilashda xatolik",
        err instanceof Error ? err.message : undefined
      );
    } finally {
      setCheckingIn(false);
    }
  };

  const handleSendSos = async () => {
    setSendingSos(true);
    try {
      const alert = await apiRequest<SOSAlert>("/api/v1/safety/sos", {
        method: "POST",
        body: {
          latitude: Number(latInput) || undefined,
          longitude: Number(lonInput) || undefined,
          message: sosMessage.trim() || "Shoshilinch yordam kerak!",
        },
      });
      setSosModalOpen(false);
      pushToast(
        "error",
        "SOS signali yuborildi!",
        `${alert.notified_recipients_count} nafar mas’ulga (ota-ona, sinf rahbari, direktor) darhol xabar ketdi.`
      );
      await loadSafetyData();
    } catch (err) {
      pushToast("error", "SOS yuborishda xatolik", err instanceof Error ? err.message : undefined);
    } finally {
      setSendingSos(false);
    }
  };

  const handleResolveSos = async (alertId: number, status: SOSStatus) => {
    setResolvingId(alertId);
    try {
      await apiRequest<SOSAlert>(`/api/v1/safety/sos/${alertId}/resolve`, {
        method: "PATCH",
        body: { status },
      });
      pushToast("success", "SOS holati yangilandi", SOS_STATUS_LABELS[status]);
      await loadSafetyData();
    } catch (err) {
      pushToast("error", "Holatni yangilashda xatolik", err instanceof Error ? err.message : undefined);
    } finally {
      setResolvingId(null);
    }
  };

  if (!user) return null;

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-extrabold tracking-tight text-slate-900">
            Xavfsizlik, GPS davomat va Bo‘sh vaqt radari
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            “Men Keldim” joylashuv tekshiruvi, dars jadvali bo‘yicha radar va shoshilinch SOS markazi
          </p>
        </div>

        {(user.role === "teacher" || user.role === "director") && students.length > 0 ? (
          <select
            value={selectedStudentId ?? ""}
            onChange={(e) => setSelectedStudentId(Number(e.target.value))}
            className="rounded-2xl border border-slate-200 bg-white px-4 py-2.5 text-sm font-bold text-slate-800 shadow-sm outline-none"
          >
            {students.map((s) => (
              <option key={s.id} value={s.id}>
                {s.full_name}
              </option>
            ))}
          </select>
        ) : null}

        {user.role === "parent" && user.linked_student_ids.length > 1 ? (
          <select
            value={selectedStudentId ?? ""}
            onChange={(e) => setSelectedStudentId(Number(e.target.value))}
            className="rounded-2xl border border-slate-200 bg-white px-4 py-2.5 text-sm font-bold text-slate-800 shadow-sm outline-none"
          >
            {user.linked_student_ids.map((sid) => (
              <option key={sid} value={sid}>
                {studentNames[sid] || `Farzand #${sid}`}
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
        <div className="grid gap-6 lg:grid-cols-12">
          {/* Left Column: Student "Men Keldim" GPS & SOS */}
          <div className="lg:col-span-5 space-y-6">
            {user.role === "student" ? (
              <form
                onSubmit={handleCheckIn}
                className="rounded-3xl border border-emerald-200/80 bg-white p-6 shadow-glass space-y-4"
              >
                <div className="flex items-center justify-between">
                  <div>
                    <h2 className="text-lg font-extrabold text-slate-900">
                      “Men Keldim” (GPS)
                    </h2>
                    <p className="text-xs text-slate-500">
                      Maktab hududiga yetib kelganingizni GPS orqali tasdiqlang
                    </p>
                  </div>
                  <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-emerald-100 text-emerald-700">
                    <MapPin className="h-5 w-5" />
                  </div>
                </div>

                <div className="flex flex-wrap gap-2">
                  <button
                    type="button"
                    disabled={geoLoading}
                    onClick={detectBrowserGps}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-50 px-3 py-2 text-xs font-bold text-indigo-700 hover:bg-indigo-100"
                  >
                    <Navigation className="h-3.5 w-3.5" />
                    {geoLoading ? "Aniqlanmoqda..." : "Joriy GPS ni olish"}
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setLatInput("41.311100");
                      setLonInput("69.240580");
                    }}
                    className="rounded-xl bg-emerald-50 px-3 py-2 text-xs font-bold text-emerald-700 hover:bg-emerald-100"
                  >
                    51-maktab ichida
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setLatInput("41.325000");
                      setLonInput("69.260000");
                    }}
                    className="rounded-xl bg-rose-50 px-3 py-2 text-xs font-bold text-rose-700 hover:bg-rose-100"
                  >
                    Hududdan tashqarida
                  </button>
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="text-xs font-bold text-slate-600">Kenglik (Latitude)</label>
                    <input
                      type="text"
                      required
                      value={latInput}
                      onChange={(e) => setLatInput(e.target.value)}
                      className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm font-mono"
                    />
                  </div>
                  <div>
                    <label className="text-xs font-bold text-slate-600">Uzunlik (Longitude)</label>
                    <input
                      type="text"
                      required
                      value={lonInput}
                      onChange={(e) => setLonInput(e.target.value)}
                      className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm font-mono"
                    />
                  </div>
                </div>

                <div>
                  <label className="text-xs font-bold text-slate-600">Izoh (ixtiyoriy)</label>
                  <input
                    type="text"
                    value={checkInNote}
                    onChange={(e) => setCheckInNote(e.target.value)}
                    placeholder="Masalan: Asosiy kirish eshigi"
                    className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2 text-sm"
                  />
                </div>

                <button
                  type="submit"
                  disabled={checkingIn}
                  className="flex w-full items-center justify-center gap-2 rounded-2xl bg-gradient-to-r from-emerald-600 to-teal-600 py-3.5 text-sm font-extrabold text-white shadow transition hover:opacity-95 disabled:opacity-50"
                >
                  {checkingIn ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : (
                    <CheckCircle2 className="h-5 w-5" />
                  )}
                  Men Keldim — Tasdiqlash
                </button>

                {lastCheckIn ? (
                  <div
                    className={`rounded-2xl border p-4 text-xs font-semibold ${
                      lastCheckIn.status === "present"
                        ? "border-emerald-200 bg-emerald-50 text-emerald-900"
                        : "border-rose-200 bg-rose-50 text-rose-900"
                    }`}
                  >
                    Holat: <strong>{ATTENDANCE_STATUS_LABELS[lastCheckIn.status]}</strong> · Maktabdan
                    masofa: <strong>{lastCheckIn.distance_meters} metr</strong>
                  </div>
                ) : null}
              </form>
            ) : null}

            {/* SOS Emergency Card */}
            <div
              id="sos"
              className="rounded-3xl border border-rose-200 bg-gradient-to-br from-rose-50 via-white to-white p-6 shadow-glass space-y-4"
            >
              <div className="flex items-center justify-between">
                <div>
                  <h2 className="text-lg font-extrabold text-rose-900">
                    Shoshilinch SOS markazi
                  </h2>
                  <p className="text-xs text-rose-700/90">
                    Ota-ona, sinf rahbari va maktab direktoriga darhol xabar yuborish
                  </p>
                </div>
                <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-rose-600 text-white shadow">
                  <ShieldAlert className="h-5 w-5" />
                </div>
              </div>

              {user.role === "student" ? (
                <div className="space-y-3">
                  <input
                    type="text"
                    value={sosMessage}
                    onChange={(e) => setSosMessage(e.target.value)}
                    placeholder="Qisqa xabar (ixtiyoriy)"
                    className="w-full rounded-xl border border-rose-200 bg-white px-3.5 py-2.5 text-sm"
                  />
                  <button
                    type="button"
                    onClick={() => setSosModalOpen(true)}
                    className="relative flex w-full items-center justify-center gap-2 rounded-2xl bg-rose-600 py-4 text-base font-extrabold text-white shadow-lg transition hover:bg-rose-700"
                  >
                    <AlertTriangle className="h-5 w-5" />
                    SOS TUGMASINI BOSISH
                  </button>
                </div>
              ) : null}

              <div className="space-y-2.5 pt-2">
                <p className="text-xs font-extrabold uppercase tracking-wide text-slate-500">
                  So‘nggi SOS signallari ({sosAlerts.length})
                </p>
                {sosAlerts.length === 0 ? (
                  <p className="rounded-2xl bg-slate-50 p-4 text-xs text-slate-500">
                    Hozircha faol SOS signallari yo‘q. Hammasi tinch!
                  </p>
                ) : (
                  sosAlerts.slice(0, 6).map((alert) => (
                    <div
                      key={alert.id}
                      className={`rounded-2xl border p-4 ${
                        alert.status === "active"
                          ? "border-rose-300 bg-rose-50/90"
                          : "border-slate-200 bg-white"
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs font-extrabold text-slate-900">
                          {studentNames[alert.student_id] || `O‘quvchi #${alert.student_id}`}
                        </span>
                        <span
                          className={`rounded-full px-2.5 py-0.5 text-[10px] font-extrabold ${
                            alert.status === "active"
                              ? "bg-rose-600 text-white"
                              : alert.status === "acknowledged"
                              ? "bg-amber-100 text-amber-800"
                              : "bg-emerald-100 text-emerald-800"
                          }`}
                        >
                          {SOS_STATUS_LABELS[alert.status]}
                        </span>
                      </div>
                      <p className="mt-1.5 text-xs text-slate-700">{alert.message}</p>
                      <p className="mt-1 text-[11px] text-slate-500">
                        {formatDateTimeUz(alert.created_at)}
                        {alert.latitude && alert.longitude
                          ? ` · GPS: ${alert.latitude.toFixed(4)}, ${alert.longitude.toFixed(4)}`
                          : ""}
                      </p>

                      {user.role !== "student" && alert.status !== "resolved" ? (
                        <div className="mt-3 flex flex-wrap gap-2">
                          {alert.status === "active" ? (
                            <button
                              type="button"
                              disabled={resolvingId === alert.id}
                              onClick={() => handleResolveSos(alert.id, "acknowledged")}
                              className="rounded-xl bg-amber-500 px-3 py-1.5 text-[11px] font-bold text-white hover:bg-amber-600"
                            >
                              Qabul qilindi
                            </button>
                          ) : null}
                          <button
                            type="button"
                            disabled={resolvingId === alert.id}
                            onClick={() => handleResolveSos(alert.id, "resolved")}
                            className="rounded-xl bg-emerald-600 px-3 py-1.5 text-[11px] font-bold text-white hover:bg-emerald-700"
                          >
                            Hal qilindi
                          </button>
                        </div>
                      ) : null}
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>

          {/* Right Column: Free-Time Radar + Attendance History */}
          <div className="lg:col-span-7 space-y-6">
            {/* Free-Time Radar Card */}
            <div className="rounded-3xl border border-slate-200/80 bg-white p-6 shadow-glass">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-2.5">
                  <div className="flex h-10 w-10 items-center justify-center rounded-2xl bg-indigo-100 text-indigo-700">
                    <Radio className="h-5 w-5" />
                  </div>
                  <div>
                    <h2 className="text-lg font-extrabold text-slate-900">
                      Bo‘sh vaqt radari
                    </h2>
                    <p className="text-xs text-slate-500">
                      Dars jadvali va oxirgi GPS belgilashning jonli solishtirmasi
                    </p>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => loadSafetyData()}
                  className="rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2 text-xs font-bold text-slate-700 hover:bg-slate-100"
                >
                  Yangilash
                </button>
              </div>

              {!radar ? (
                <div className="mt-4">
                  <EmptyState
                    icon={<Compass className="h-6 w-6" />}
                    title="Radar ma’lumoti topilmadi"
                    description="Tekshirish uchun yuqoridan o‘quvchini tanlang."
                  />
                </div>
              ) : (
                <div className="mt-5 space-y-4">
                  <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl bg-slate-50 p-4">
                    <div>
                      <p className="text-sm font-extrabold text-slate-900">
                        {radar.student_name}{" "}
                        {radar.class_name ? `(${radar.class_name})` : ""}
                      </p>
                      <p className="mt-0.5 text-xs text-slate-500">
                        Jadval holati:{" "}
                        <strong>
                          {RADAR_SCHEDULE_LABELS[radar.schedule_state] || radar.schedule_state}
                        </strong>
                      </p>
                    </div>
                    <span
                      className={`rounded-full border px-3 py-1 text-xs font-extrabold ${
                        RADAR_SAFETY_LABELS[radar.safety_status]?.colorClass ||
                        "bg-slate-100 text-slate-700 border-slate-200"
                      }`}
                    >
                      {RADAR_SAFETY_LABELS[radar.safety_status]?.label || radar.safety_status}
                    </span>
                  </div>

                  <p className="rounded-2xl border border-indigo-100 bg-indigo-50/50 p-4 text-sm font-medium leading-6 text-slate-800">
                    {radar.advisory_message}
                  </p>

                  <div className="grid gap-3 sm:grid-cols-2">
                    <div className="rounded-2xl border border-slate-200/80 p-4">
                      <p className="text-[11px] font-bold uppercase text-slate-400">
                        Hozirgi / Keyingi dars
                      </p>
                      {radar.current_slot ? (
                        <div className="mt-1.5">
                          <p className="text-sm font-extrabold text-slate-900">
                            {radar.current_slot.subject_name}
                          </p>
                          <p className="text-xs text-slate-600">
                            {formatShortTime(radar.current_slot.start_time)}–
                            {formatShortTime(radar.current_slot.end_time)} ·{" "}
                            {radar.current_slot.room}-xona
                          </p>
                        </div>
                      ) : radar.next_slot ? (
                        <div className="mt-1.5">
                          <p className="text-sm font-extrabold text-slate-900">
                            Keyingi: {radar.next_slot.subject_name}
                          </p>
                          <p className="text-xs text-slate-600">
                            {formatShortTime(radar.next_slot.start_time)}–
                            {formatShortTime(radar.next_slot.end_time)} ·{" "}
                            {radar.next_slot.room}-xona
                          </p>
                        </div>
                      ) : (
                        <p className="mt-1.5 text-xs text-slate-500">
                          Bugungi darslar yakunlangan.
                        </p>
                      )}
                    </div>

                    <div className="rounded-2xl border border-slate-200/80 p-4">
                      <p className="text-[11px] font-bold uppercase text-slate-400">
                        Oxirgi GPS tekshiruvi
                      </p>
                      {radar.last_check_in_time ? (
                        <div className="mt-1.5">
                          <p className="text-sm font-extrabold text-slate-900">
                            {radar.latest_attendance_status
                              ? ATTENDANCE_STATUS_LABELS[radar.latest_attendance_status]
                              : "Qayd etilgan"}
                          </p>
                          <p className="text-xs text-slate-600">
                            {formatDateTimeUz(radar.last_check_in_time)}
                            {radar.last_distance_meters !== null
                              ? ` · ${radar.last_distance_meters} m`
                              : ""}
                          </p>
                        </div>
                      ) : (
                        <p className="mt-1.5 text-xs text-slate-500">
                          Bugun hali GPS check-in qilinmagan.
                        </p>
                      )}
                    </div>
                  </div>
                </div>
              )}
            </div>

            {/* Attendance Logs Table */}
            <div className="rounded-3xl border border-slate-200/80 bg-white p-6 shadow-glass">
              <div className="flex items-center gap-2">
                <Clock className="h-5 w-5 text-indigo-600" />
                <h2 className="text-base font-extrabold text-slate-900">
                  Davomat va GPS qaydlar tarixi
                </h2>
              </div>

              <div className="mt-4 space-y-2.5">
                {attendanceLogs.length === 0 ? (
                  <p className="rounded-2xl bg-slate-50 p-5 text-center text-xs text-slate-500">
                    Hozircha davomat qaydlari mavjud emas.
                  </p>
                ) : (
                  attendanceLogs.map((log) => (
                    <div
                      key={log.id}
                      className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-100 bg-slate-50/70 p-3.5"
                    >
                      <div>
                        <p className="text-xs font-extrabold text-slate-900">
                          {formatDateTimeUz(log.check_in_time)}
                        </p>
                        <p className="mt-0.5 text-xs text-slate-500">
                          {log.note ||
                            (log.distance_meters !== null
                              ? `Maktabdan masofa: ${log.distance_meters} metr`
                              : "Tizim qaydi")}
                        </p>
                      </div>
                      <span
                        className={`inline-flex items-center gap-1 rounded-full px-3 py-1 text-xs font-bold ${
                          log.status === "present"
                            ? "bg-emerald-100 text-emerald-800"
                            : log.status === "excused"
                            ? "bg-indigo-100 text-indigo-800"
                            : log.status === "outside_geofence"
                            ? "bg-rose-100 text-rose-800"
                            : "bg-amber-100 text-amber-800"
                        }`}
                      >
                        <ShieldCheck className="h-3.5 w-3.5" />
                        {ATTENDANCE_STATUS_LABELS[log.status]}
                      </span>
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>
        </div>
      )}

      <ConfirmModal
        open={sosModalOpen}
        danger
        title="Shoshilinch SOS signalini yuborasizmi?"
        description="Hozirgi joylashuvingiz va xabaringiz ota-onangiz, sinf rahbaringiz va maktab direktoriga darhol yuboriladi."
        confirmLabel="Ha, SOS yuborish"
        loading={sendingSos}
        onConfirm={handleSendSos}
        onCancel={() => setSosModalOpen(false)}
      />
    </div>
  );
}
