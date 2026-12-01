"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  ArrowRight,
  Building2,
  GraduationCap,
  KeyRound,
  Loader2,
  Mail,
  MapPin,
  Phone,
  ShieldCheck,
  User as UserIcon,
} from "lucide-react";
import { useAuth } from "@/components/providers/AuthProvider";
import { useToast } from "@/components/providers/ToastProvider";
import { apiRequest } from "@/lib/api";
import { ROLE_LABELS } from "@/lib/format";
import type {
  BootstrapStatusResponse,
  PublicSchoolOption,
  UserRole,
} from "@/lib/types";

type AuthMode = "login" | "register" | "bootstrap";

export default function LoginPage() {
  const { user, loading, login, register, bootstrapSchool } = useAuth();
  const { pushToast } = useToast();
  const router = useRouter();

  const [mode, setMode] = useState<AuthMode>("login");
  const [submitting, setSubmitting] = useState(false);
  const [needsBootstrap, setNeedsBootstrap] = useState(false);
  const [schools, setSchools] = useState<PublicSchoolOption[]>([]);
  const [checkingBootstrap, setCheckingBootstrap] = useState(true);

  // Login / Register shared fields
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [phone, setPhone] = useState("");
  const [role, setRole] = useState<UserRole>("student");
  const [selectedSchoolId, setSelectedSchoolId] = useState<string>("");

  // First-time School + Director bootstrap fields
  const [schoolName, setSchoolName] = useState("");
  const [schoolCode, setSchoolCode] = useState("");
  const [schoolRegion, setSchoolRegion] = useState("Toshkent shahri");
  const [schoolDistrict, setSchoolDistrict] = useState("");
  const [schoolAddress, setSchoolAddress] = useState("");

  useEffect(() => {
    if (!loading && user) {
      router.replace("/dashboard");
    }
  }, [loading, user, router]);

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const statusRes = await apiRequest<BootstrapStatusResponse>(
          "/api/v1/auth/bootstrap-status",
          { skipAuth: true }
        );
        if (!active) return;
        setNeedsBootstrap(statusRes.needs_bootstrap);
        setSchools(statusRes.schools);
        if (statusRes.schools[0]) {
          setSelectedSchoolId(String(statusRes.schools[0].id));
        }
        if (statusRes.needs_bootstrap) {
          setMode("bootstrap");
        }
      } catch {
        // Keep standard login mode if bootstrap-status check fails
      } finally {
        if (active) setCheckingBootstrap(false);
      }
    })();
    return () => {
      active = false;
    };
  }, []);

  const handleLoginSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!email.trim() || !password) {
      pushToast("warning", "Maydonlarni to‘ldiring", "Elektron pochta va parolni kiriting.");
      return;
    }
    setSubmitting(true);
    try {
      const me = await login(email, password);
      pushToast("success", `Xush kelibsiz, ${me.full_name}!`, ROLE_LABELS[me.role]);
      router.replace("/dashboard");
    } catch (err) {
      pushToast(
        "error",
        "Kirish amalga oshmadi",
        err instanceof Error ? err.message : "Ma’lumotlarni tekshirib qayta urinib ko‘ring."
      );
    } finally {
      setSubmitting(false);
    }
  };

  const handleRegisterSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (password.length < 8) {
      pushToast("warning", "Parol juda qisqa", "Parol kamida 8 ta belgidan iborat bo‘lishi kerak.");
      return;
    }
    setSubmitting(true);
    try {
      const me = await register({
        email,
        password,
        full_name: fullName,
        role,
        phone,
        school_id: selectedSchoolId ? Number(selectedSchoolId) : null,
      });
      pushToast("success", "Ro‘yxatdan o‘tish muvaffaqiyatli!", `Xush kelibsiz, ${me.full_name}`);
      router.replace("/dashboard");
    } catch (err) {
      pushToast(
        "error",
        "Ro‘yxatdan o‘tishda xatolik",
        err instanceof Error ? err.message : "Qayta urinib ko‘ring."
      );
    } finally {
      setSubmitting(false);
    }
  };

  const handleBootstrapSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (password.length < 8) {
      pushToast("warning", "Parol juda qisqa", "Parol kamida 8 ta belgidan iborat bo‘lishi kerak.");
      return;
    }
    setSubmitting(true);
    try {
      const me = await bootstrapSchool({
        school_name: schoolName.trim(),
        school_code: schoolCode.trim(),
        region: schoolRegion.trim() || "Toshkent shahri",
        district: schoolDistrict.trim() || "Markaziy tuman",
        address: schoolAddress.trim(),
        director_full_name: fullName.trim(),
        director_email: email.trim(),
        director_password: password,
        director_phone: phone.trim() || undefined,
      });
      pushToast(
        "success",
        "Maktab va direktor hisobi yaratildi!",
        `Xush kelibsiz, ${me.full_name}`
      );
      router.replace("/dashboard");
    } catch (err) {
      pushToast(
        "error",
        "Maktab yaratishda xatolik",
        err instanceof Error ? err.message : "Ma’lumotlarni tekshirib qayta urinib ko‘ring."
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen px-4 py-10 sm:px-6 lg:px-8 flex items-center justify-center">
      <div className="w-full max-w-lg rounded-[32px] border border-slate-200/80 bg-white/95 p-6 sm:p-8 shadow-glass backdrop-blur-xl">
        {/* Header */}
        <div className="flex items-center gap-3.5">
          <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-gradient-to-br from-indigo-600 to-violet-600 text-white shadow-glow">
            <GraduationCap className="h-7 w-7" />
          </div>
          <div>
            <h1 className="text-xl font-extrabold tracking-tight text-slate-900">
              Mening Maktabim
            </h1>
            <p className="text-xs font-medium text-slate-500">
              Aqlli maktab boshqaruvi va ta’lim ekotizimi
            </p>
          </div>
        </div>

        {/* Mode Switcher */}
        <div
          className={`mt-7 grid gap-1 rounded-2xl bg-slate-100 p-1 ${
            needsBootstrap ? "grid-cols-3" : "grid-cols-2"
          }`}
        >
          {needsBootstrap ? (
            <button
              type="button"
              onClick={() => setMode("bootstrap")}
              className={`rounded-xl py-2.5 text-xs sm:text-sm font-bold transition ${
                mode === "bootstrap"
                  ? "bg-white text-indigo-700 shadow-sm"
                  : "text-slate-600 hover:text-slate-900"
              }`}
            >
              Maktab yaratish
            </button>
          ) : null}
          <button
            type="button"
            onClick={() => setMode("login")}
            className={`rounded-xl py-2.5 text-xs sm:text-sm font-bold transition ${
              mode === "login"
                ? "bg-white text-indigo-700 shadow-sm"
                : "text-slate-600 hover:text-slate-900"
            }`}
          >
            Tizimga kirish
          </button>
          <button
            type="button"
            onClick={() => setMode("register")}
            className={`rounded-xl py-2.5 text-xs sm:text-sm font-bold transition ${
              mode === "register"
                ? "bg-white text-indigo-700 shadow-sm"
                : "text-slate-600 hover:text-slate-900"
            }`}
          >
            Ro‘yxatdan o‘tish
          </button>
        </div>

        {checkingBootstrap ? (
          <div className="flex items-center justify-center py-12">
            <Loader2 className="h-6 w-6 animate-spin text-indigo-600" />
          </div>
        ) : null}

        {/* BOOTSTRAP: First School + Director */}
        {!checkingBootstrap && mode === "bootstrap" && needsBootstrap ? (
          <form onSubmit={handleBootstrapSubmit} className="mt-6 space-y-3.5">
            <div className="rounded-2xl border border-indigo-100 bg-indigo-50/70 px-4 py-3 text-xs font-medium text-indigo-900">
              Tizim toza holatda. Ishni boshlash uchun maktabingiz va direktor hisobini ro‘yxatdan o‘tkazing.
            </div>

            <div className="grid gap-3 sm:grid-cols-3">
              <div className="sm:col-span-2">
                <label className="block text-xs font-bold uppercase tracking-wide text-slate-600">
                  Maktab nomi
                </label>
                <div className="relative mt-1">
                  <Building2 className="pointer-events-none absolute left-3.5 top-3.5 h-4 w-4 text-slate-400" />
                  <input
                    type="text"
                    required
                    minLength={3}
                    value={schoolName}
                    onChange={(e) => setSchoolName(e.target.value)}
                    placeholder="Masalan: 1-sonli umumta’lim maktabi"
                    className="w-full rounded-2xl border border-slate-200 bg-slate-50/70 py-3 pl-10 pr-3 text-sm font-medium outline-none focus:border-indigo-500 focus:bg-white"
                  />
                </div>
              </div>
              <div>
                <label className="block text-xs font-bold uppercase tracking-wide text-slate-600">
                  Maktab kodi
                </label>
                <input
                  type="text"
                  required
                  minLength={2}
                  value={schoolCode}
                  onChange={(e) => setSchoolCode(e.target.value)}
                  placeholder="TSH-001"
                  className="mt-1 w-full rounded-2xl border border-slate-200 bg-slate-50/70 px-3.5 py-3 text-sm font-semibold uppercase outline-none focus:border-indigo-500 focus:bg-white"
                />
              </div>
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <label className="block text-xs font-bold uppercase tracking-wide text-slate-600">
                  Viloyat / Shahar
                </label>
                <input
                  type="text"
                  required
                  value={schoolRegion}
                  onChange={(e) => setSchoolRegion(e.target.value)}
                  placeholder="Toshkent shahri"
                  className="mt-1 w-full rounded-2xl border border-slate-200 bg-slate-50/70 px-3.5 py-3 text-sm outline-none focus:border-indigo-500 focus:bg-white"
                />
              </div>
              <div>
                <label className="block text-xs font-bold uppercase tracking-wide text-slate-600">
                  Tuman
                </label>
                <input
                  type="text"
                  required
                  value={schoolDistrict}
                  onChange={(e) => setSchoolDistrict(e.target.value)}
                  placeholder="Yunusobod tumani"
                  className="mt-1 w-full rounded-2xl border border-slate-200 bg-slate-50/70 px-3.5 py-3 text-sm outline-none focus:border-indigo-500 focus:bg-white"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-bold uppercase tracking-wide text-slate-600">
                Maktab manzili
              </label>
              <div className="relative mt-1">
                <MapPin className="pointer-events-none absolute left-3.5 top-3.5 h-4 w-4 text-slate-400" />
                <input
                  type="text"
                  required
                  minLength={5}
                  value={schoolAddress}
                  onChange={(e) => setSchoolAddress(e.target.value)}
                  placeholder="Ko‘cha va uy raqami"
                  className="w-full rounded-2xl border border-slate-200 bg-slate-50/70 py-3 pl-10 pr-4 text-sm outline-none focus:border-indigo-500 focus:bg-white"
                />
              </div>
            </div>

            <div className="border-t border-slate-100 pt-3">
              <p className="text-xs font-extrabold uppercase tracking-wide text-indigo-700">
                Direktor hisobi
              </p>
            </div>

            <div>
              <label className="block text-xs font-bold uppercase tracking-wide text-slate-600">
                Direktor F.I.Sh
              </label>
              <div className="relative mt-1">
                <UserIcon className="pointer-events-none absolute left-3.5 top-3.5 h-4 w-4 text-slate-400" />
                <input
                  type="text"
                  required
                  minLength={2}
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder="To‘liq ism-sharif"
                  className="w-full rounded-2xl border border-slate-200 bg-slate-50/70 py-3 pl-10 pr-4 text-sm font-medium outline-none focus:border-indigo-500 focus:bg-white"
                />
              </div>
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <label className="block text-xs font-bold uppercase tracking-wide text-slate-600">
                  Elektron pochta
                </label>
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="direktor@maktab.uz"
                  className="mt-1 w-full rounded-2xl border border-slate-200 bg-slate-50/70 px-3.5 py-3 text-sm font-medium outline-none focus:border-indigo-500 focus:bg-white"
                />
              </div>
              <div>
                <label className="block text-xs font-bold uppercase tracking-wide text-slate-600">
                  Telefon (ixtiyoriy)
                </label>
                <input
                  type="text"
                  value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                  placeholder="+99890..."
                  className="mt-1 w-full rounded-2xl border border-slate-200 bg-slate-50/70 px-3.5 py-3 text-sm outline-none focus:border-indigo-500 focus:bg-white"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-bold uppercase tracking-wide text-slate-600">
                Parol (kamida 8 belgi)
              </label>
              <input
                type="password"
                required
                minLength={8}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Kuchli parol kiriting"
                className="mt-1 w-full rounded-2xl border border-slate-200 bg-slate-50/70 px-4 py-3 text-sm font-medium outline-none focus:border-indigo-500 focus:bg-white"
              />
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="mt-2 flex w-full items-center justify-center gap-2 rounded-2xl bg-gradient-to-r from-indigo-600 to-violet-600 py-3.5 text-sm font-bold text-white shadow-glow transition hover:opacity-95 disabled:opacity-60"
            >
              {submitting ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <>
                  <span>Maktabni ishga tushirish</span>
                  <ArrowRight className="h-4 w-4" />
                </>
              )}
            </button>
          </form>
        ) : null}

        {/* LOGIN */}
        {!checkingBootstrap && mode === "login" ? (
          <form onSubmit={handleLoginSubmit} className="mt-6 space-y-4">
            <div>
              <label className="block text-xs font-bold uppercase tracking-wide text-slate-600">
                Elektron pochta
              </label>
              <div className="relative mt-1.5">
                <Mail className="pointer-events-none absolute left-3.5 top-3.5 h-4 w-4 text-slate-400" />
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="Elektron pochtangizni kiriting"
                  className="w-full rounded-2xl border border-slate-200 bg-slate-50/70 py-3 pl-10 pr-4 text-sm font-medium text-slate-900 outline-none transition focus:border-indigo-500 focus:bg-white focus:ring-4 focus:ring-indigo-500/10"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-bold uppercase tracking-wide text-slate-600">
                Parol
              </label>
              <div className="relative mt-1.5">
                <KeyRound className="pointer-events-none absolute left-3.5 top-3.5 h-4 w-4 text-slate-400" />
                <input
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Parolingizni kiriting"
                  className="w-full rounded-2xl border border-slate-200 bg-slate-50/70 py-3 pl-10 pr-4 text-sm font-medium text-slate-900 outline-none transition focus:border-indigo-500 focus:bg-white focus:ring-4 focus:ring-indigo-500/10"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="mt-2 flex w-full items-center justify-center gap-2 rounded-2xl bg-gradient-to-r from-indigo-600 to-violet-600 py-3.5 text-sm font-bold text-white shadow-glow transition hover:opacity-95 disabled:opacity-60"
            >
              {submitting ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <>
                  <span>Kirish</span>
                  <ArrowRight className="h-4 w-4" />
                </>
              )}
            </button>
          </form>
        ) : null}

        {/* REGISTER */}
        {!checkingBootstrap && mode === "register" ? (
          <form onSubmit={handleRegisterSubmit} className="mt-6 space-y-3.5">
            <div>
              <label className="block text-xs font-bold uppercase tracking-wide text-slate-600">
                F.I.Sh (To‘liq ism)
              </label>
              <div className="relative mt-1">
                <UserIcon className="pointer-events-none absolute left-3.5 top-3.5 h-4 w-4 text-slate-400" />
                <input
                  type="text"
                  required
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder="To‘liq ism-sharifingiz"
                  className="w-full rounded-2xl border border-slate-200 bg-slate-50/70 py-3 pl-10 pr-4 text-sm font-medium text-slate-900 outline-none focus:border-indigo-500 focus:bg-white"
                />
              </div>
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <label className="block text-xs font-bold uppercase tracking-wide text-slate-600">
                  Rolingiz
                </label>
                <select
                  value={role}
                  onChange={(e) => setRole(e.target.value as UserRole)}
                  className="mt-1 w-full rounded-2xl border border-slate-200 bg-slate-50/70 px-4 py-3 text-sm font-semibold text-slate-900 outline-none focus:border-indigo-500 focus:bg-white"
                >
                  <option value="student">O‘quvchi</option>
                  <option value="parent">Ota-ona</option>
                  <option value="teacher">O‘qituvchi</option>
                  <option value="director">Maktab direktori</option>
                </select>
              </div>

              <div>
                <label className="block text-xs font-bold uppercase tracking-wide text-slate-600">
                  Maktab
                </label>
                <select
                  value={selectedSchoolId}
                  onChange={(e) => setSelectedSchoolId(e.target.value)}
                  className="mt-1 w-full rounded-2xl border border-slate-200 bg-slate-50/70 px-3.5 py-3 text-sm font-semibold text-slate-900 outline-none focus:border-indigo-500 focus:bg-white"
                >
                  {schools.length === 0 ? (
                    <option value="">Hozircha maktab yo‘q</option>
                  ) : (
                    schools.map((s) => (
                      <option key={s.id} value={s.id}>
                        {s.name} ({s.code})
                      </option>
                    ))
                  )}
                </select>
              </div>
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <label className="block text-xs font-bold uppercase tracking-wide text-slate-600">
                  Elektron pochta
                </label>
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="ism@maktab.uz"
                  className="mt-1 w-full rounded-2xl border border-slate-200 bg-slate-50/70 px-3.5 py-3 text-sm font-medium outline-none focus:border-indigo-500 focus:bg-white"
                />
              </div>
              <div>
                <label className="block text-xs font-bold uppercase tracking-wide text-slate-600">
                  Telefon (ixtiyoriy)
                </label>
                <div className="relative mt-1">
                  <Phone className="pointer-events-none absolute left-3 top-3.5 h-4 w-4 text-slate-400" />
                  <input
                    type="text"
                    value={phone}
                    onChange={(e) => setPhone(e.target.value)}
                    placeholder="+99890..."
                    className="w-full rounded-2xl border border-slate-200 bg-slate-50/70 py-3 pl-9 pr-3 text-sm font-medium outline-none focus:border-indigo-500 focus:bg-white"
                  />
                </div>
              </div>
            </div>

            <div>
              <label className="block text-xs font-bold uppercase tracking-wide text-slate-600">
                Parol (kamida 8 belgi)
              </label>
              <input
                type="password"
                required
                minLength={8}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Kuchli parol kiriting"
                className="mt-1 w-full rounded-2xl border border-slate-200 bg-slate-50/70 px-4 py-3 text-sm font-medium outline-none focus:border-indigo-500 focus:bg-white"
              />
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="mt-2 flex w-full items-center justify-center gap-2 rounded-2xl bg-gradient-to-r from-indigo-600 to-violet-600 py-3.5 text-sm font-bold text-white shadow-glow transition hover:opacity-95 disabled:opacity-60"
            >
              {submitting ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <>
                  <span>Hisob yaratish</span>
                  <ArrowRight className="h-4 w-4" />
                </>
              )}
            </button>
          </form>
        ) : null}

        <div className="mt-6 flex items-center gap-2.5 rounded-2xl bg-emerald-50/80 px-4 py-3 text-xs font-medium text-emerald-800 border border-emerald-200/60">
          <ShieldCheck className="h-4 w-4 shrink-0 text-emerald-600" />
          <span>
            Barcha baholar, xavfsizlik signallari va maxfiy murojaatlar himoyalangan ulanish orqali saqlanadi.
          </span>
        </div>
      </div>
    </div>
  );
}
