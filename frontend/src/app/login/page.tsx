"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  ArrowRight,
  GraduationCap,
  KeyRound,
  Loader2,
  Mail,
  Phone,
  ShieldCheck,
  Sparkles,
  User as UserIcon,
  Zap,
} from "lucide-react";
import { useAuth } from "@/components/providers/AuthProvider";
import { useToast } from "@/components/providers/ToastProvider";
import {
  ROLE_BADGE_CLASSES,
  ROLE_LABELS,
  SEEDED_DEMO_ACCOUNTS,
  type DemoAccount,
} from "@/lib/format";
import type { UserRole } from "@/lib/types";

export default function LoginPage() {
  const { user, loading, login, register } = useAuth();
  const { pushToast } = useToast();
  const router = useRouter();

  const [mode, setMode] = useState<"login" | "register">("login");
  const [submitting, setSubmitting] = useState(false);

  // Login fields
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  // Register fields
  const [fullName, setFullName] = useState("");
  const [phone, setPhone] = useState("");
  const [role, setRole] = useState<UserRole>("student");

  useEffect(() => {
    if (!loading && user) {
      router.replace("/dashboard");
    }
  }, [loading, user, router]);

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

  const handleQuickDemoLogin = async (account: DemoAccount) => {
    setMode("login");
    setEmail(account.email);
    setPassword(account.password);
    setSubmitting(true);
    try {
      const me = await login(account.email, account.password);
      pushToast("success", `Xush kelibsiz, ${me.full_name}!`, ROLE_LABELS[me.role]);
      router.replace("/dashboard");
    } catch (err) {
      pushToast(
        "error",
        "Tezkor kirish amalga oshmadi",
        err instanceof Error ? err.message : "Server ishlayotganini va seed.py bajarilganini tekshiring."
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen px-4 py-8 sm:px-6 lg:px-8 flex items-center justify-center">
      <div className="mx-auto grid w-full max-w-6xl gap-6 lg:grid-cols-12">
        {/* Left Auth Card */}
        <div className="lg:col-span-5 flex flex-col justify-between rounded-[32px] border border-slate-200/80 bg-white/95 p-6 sm:p-8 shadow-glass backdrop-blur-xl">
          <div>
            <div className="flex items-center gap-3">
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

            <div className="mt-7 grid grid-cols-2 rounded-2xl bg-slate-100 p-1">
              <button
                type="button"
                onClick={() => setMode("login")}
                className={`rounded-xl py-2.5 text-sm font-bold transition ${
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
                className={`rounded-xl py-2.5 text-sm font-bold transition ${
                  mode === "register"
                    ? "bg-white text-indigo-700 shadow-sm"
                    : "text-slate-600 hover:text-slate-900"
                }`}
              >
                Ro‘yxatdan o‘tish
              </button>
            </div>

            {mode === "login" ? (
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
                      placeholder="masalan: jasur@maktab51.uz"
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
            ) : (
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
                      placeholder="Karimov Sardor Akmalovich"
                      className="w-full rounded-2xl border border-slate-200 bg-slate-50/70 py-3 pl-10 pr-4 text-sm font-medium text-slate-900 outline-none focus:border-indigo-500 focus:bg-white"
                    />
                  </div>
                </div>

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
                      placeholder="ism@maktab51.uz"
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
            )}
          </div>

          <div className="mt-6 flex items-center gap-2 rounded-2xl bg-emerald-50/80 px-4 py-3 text-xs font-medium text-emerald-800 border border-emerald-200/60">
            <ShieldCheck className="h-4 w-4 shrink-0 text-emerald-600" />
            <span>
              Barcha baholar, xavfsizlik signallari va maxfiy murojaatlar himoyalangan ulanish orqali saqlanadi.
            </span>
          </div>
        </div>

        {/* Right Showcase & 1-Click Seeded Role Login Panel */}
        <div className="lg:col-span-7 flex flex-col justify-between rounded-[32px] border border-slate-200/80 bg-gradient-to-br from-slate-900 via-indigo-950 to-slate-900 p-6 sm:p-8 text-white shadow-2xl">
          <div>
            <span className="inline-flex items-center gap-1.5 rounded-full border border-white/15 bg-white/10 px-3 py-1 text-xs font-semibold text-indigo-200">
              <Sparkles className="h-3.5 w-3.5 text-amber-300" />
              51-sonli maktab · Tezkor sinov hisoblari
            </span>
            <h2 className="mt-4 text-2xl font-extrabold tracking-tight sm:text-3xl">
              Har bir rol uchun bir bosishda haqiqiy kirish
            </h2>
            <p className="mt-2 text-sm leading-6 text-slate-300">
              Quyidagi tayyor maktab hisoblaridan birini tanlang — tizim haqiqiy hisob bilan kirib,
              o‘sha rolning barcha imkoniyatlarini ochib beradi.
            </p>

            <div className="mt-6 grid gap-2.5 sm:grid-cols-2">
              {SEEDED_DEMO_ACCOUNTS.map((acc) => (
                <button
                  key={acc.email}
                  type="button"
                  disabled={submitting}
                  onClick={() => handleQuickDemoLogin(acc)}
                  className="group flex items-center justify-between gap-3 rounded-2xl border border-white/10 bg-white/5 p-3.5 text-left transition hover:border-indigo-400/50 hover:bg-white/10 disabled:opacity-50"
                >
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <p className="truncate text-sm font-bold text-white">{acc.label}</p>
                    </div>
                    <p className="mt-0.5 truncate text-xs text-slate-300">{acc.hint}</p>
                    <p className="mt-1 truncate text-[11px] font-medium text-indigo-300/90">
                      {acc.email}
                    </p>
                  </div>
                  <div className="flex flex-col items-end gap-1.5 shrink-0">
                    <span
                      className={`rounded-full border px-2 py-0.5 text-[10px] font-bold ${
                        ROLE_BADGE_CLASSES[acc.role]
                      }`}
                    >
                      {ROLE_LABELS[acc.role]}
                    </span>
                    <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-indigo-200 group-hover:text-white">
                      <Zap className="h-3 w-3 text-amber-300" />
                      Kirish
                    </span>
                  </div>
                </button>
              ))}
            </div>
          </div>

          <div className="mt-6 grid grid-cols-3 gap-3 border-t border-white/10 pt-5 text-center">
            <div className="rounded-2xl bg-white/5 p-3">
              <p className="text-lg font-extrabold text-amber-300">Sirli Baho</p>
              <p className="mt-0.5 text-[11px] text-slate-300">Yulduzlar va do‘kon</p>
            </div>
            <div className="rounded-2xl bg-white/5 p-3">
              <p className="text-lg font-extrabold text-emerald-300">GPS Radar</p>
              <p className="mt-0.5 text-[11px] text-slate-300">Men Keldim va SOS</p>
            </div>
            <div className="rounded-2xl bg-white/5 p-3">
              <p className="text-lg font-extrabold text-sky-300">AI Darsxona</p>
              <p className="mt-0.5 text-[11px] text-slate-300">10 ta test va Spravka</p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
