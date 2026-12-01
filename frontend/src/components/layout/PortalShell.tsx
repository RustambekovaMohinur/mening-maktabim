"use client";

import React, { useMemo, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  BarChart3,
  BookOpenCheck,
  BrainCircuit,
  CalendarClock,
  Flame,
  GraduationCap,
  LayoutDashboard,
  LockKeyhole,
  LogOut,
  Menu,
  ShieldAlert,
  Sparkles,
  Trophy,
  X,
} from "lucide-react";
import { useAuth } from "@/components/providers/AuthProvider";
import { NotificationBell } from "@/components/layout/NotificationBell";
import { getInitials, ROLE_BADGE_CLASSES, ROLE_LABELS } from "@/lib/format";
import type { UserRole } from "@/lib/types";

interface NavItem {
  href: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  roles: UserRole[];
  badge?: string;
}

const NAV_ITEMS: NavItem[] = [
  {
    href: "/dashboard",
    label: "Bosh sahifa",
    icon: LayoutDashboard,
    roles: ["director", "teacher", "student", "parent"],
  },
  {
    href: "/timetable",
    label: "Dars jadvali va vazifalar",
    icon: CalendarClock,
    roles: ["director", "teacher", "student", "parent"],
  },
  {
    href: "/grades",
    label: "Jurnal va baholar",
    icon: BookOpenCheck,
    roles: ["director", "teacher", "student", "parent"],
  },
  {
    href: "/gamification",
    label: "Yulduzchalar va do‘kon",
    icon: Trophy,
    roles: ["director", "teacher", "student", "parent"],
  },
  {
    href: "/ai-study",
    label: "AI darsxona va spravka",
    icon: BrainCircuit,
    roles: ["director", "teacher", "student", "parent"],
  },
  {
    href: "/safety",
    label: "Xavfsizlik va GPS radar",
    icon: ShieldAlert,
    roles: ["director", "teacher", "student", "parent"],
  },
  {
    href: "/secret-reports",
    label: "Maxfiy ariza",
    icon: LockKeyhole,
    roles: ["student", "director"],
  },
  {
    href: "/reports",
    label: "1 tugmali hisobot",
    icon: BarChart3,
    roles: ["director", "teacher"],
  },
];

export function PortalShell({ children }: { children: React.ReactNode }) {
  const { user, progress, logout } = useAuth();
  const pathname = usePathname();
  const [mobileOpen, setMobileOpen] = useState(false);

  const visibleNav = useMemo(() => {
    if (!user) return [];
    return NAV_ITEMS.filter((item) => item.roles.includes(user.role));
  }, [user]);

  if (!user) return null;

  const sidebarContent = (
    <div className="flex h-full flex-col">
      <div className="flex items-center gap-3 px-4 py-5">
        <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-gradient-to-br from-indigo-600 to-violet-600 text-white shadow-glow">
          <GraduationCap className="h-6 w-6" />
        </div>
        <div className="min-w-0">
          <p className="truncate text-base font-extrabold tracking-tight text-slate-900">
            Mening Maktabim
          </p>
          <p className="truncate text-xs font-medium text-slate-500">
            Aqlli maktab tizimi
          </p>
        </div>
      </div>

      <nav className="flex-1 space-y-1 px-3 py-2 overflow-y-auto">
        {visibleNav.map((item) => {
          const Icon = item.icon;
          const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
          return (
            <Link
              key={item.href}
              href={item.href}
              onClick={() => setMobileOpen(false)}
              className={`group flex items-center gap-3 rounded-2xl px-3.5 py-2.5 text-sm font-semibold transition ${
                active
                  ? "bg-indigo-600 text-white shadow-glow"
                  : "text-slate-600 hover:bg-slate-100/90 hover:text-slate-900"
              }`}
            >
              <Icon
                className={`h-5 w-5 shrink-0 ${
                  active ? "text-white" : "text-slate-400 group-hover:text-indigo-600"
                }`}
              />
              <span className="truncate">{item.label}</span>
            </Link>
          );
        })}
      </nav>

      <div className="border-t border-slate-200/70 p-4">
        <div className="rounded-2xl bg-slate-100/80 p-3">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-indigo-600 text-xs font-bold text-white">
              {getInitials(user.full_name)}
            </div>
            <div className="min-w-0">
              <p className="truncate text-xs font-bold text-slate-900">{user.full_name}</p>
              <p className="truncate text-[11px] text-slate-500">
                {user.school_name || "Mening Maktabim"}
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={logout}
            className="mt-3 flex w-full items-center justify-center gap-2 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 transition hover:border-rose-200 hover:bg-rose-50 hover:text-rose-700"
          >
            <LogOut className="h-3.5 w-3.5" />
            Tizimdan chiqish
          </button>
        </div>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:fixed lg:inset-y-0 lg:flex lg:w-72 lg:flex-col border-r border-slate-200/80 bg-white/85 backdrop-blur-xl z-30">
        {sidebarContent}
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen ? (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-slate-950/50 backdrop-blur-xs"
            onClick={() => setMobileOpen(false)}
          />
          <div className="relative flex w-72 max-w-[85vw] flex-col bg-white shadow-2xl">
            <button
              type="button"
              onClick={() => setMobileOpen(false)}
              aria-label="Menyuni yopish"
              className="absolute right-3 top-4 rounded-xl p-2 text-slate-500 hover:bg-slate-100"
            >
              <X className="h-5 w-5" />
            </button>
            {sidebarContent}
          </div>
        </div>
      ) : null}

      {/* Main Column */}
      <div className="flex flex-1 flex-col lg:pl-72 min-w-0">
        <header className="sticky top-0 z-20 border-b border-slate-200/80 bg-white/80 backdrop-blur-xl">
          <div className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-3 px-4 sm:px-6 lg:px-8">
            <div className="flex items-center gap-3 min-w-0">
              <button
                type="button"
                onClick={() => setMobileOpen(true)}
                aria-label="Menyuni ochish"
                className="flex h-10 w-10 items-center justify-center rounded-2xl border border-slate-200 bg-white text-slate-700 lg:hidden"
              >
                <Menu className="h-5 w-5" />
              </button>
              <div className="min-w-0">
                <div className="flex items-center gap-2">
                  <p className="truncate text-sm font-bold text-slate-900 sm:text-base">
                    {user.full_name}
                  </p>
                  <span
                    className={`hidden sm:inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-bold ${
                      ROLE_BADGE_CLASSES[user.role]
                    }`}
                  >
                    {ROLE_LABELS[user.role]}
                  </span>
                </div>
                <p className="hidden truncate text-xs text-slate-500 md:block">
                  {user.school_name || "Mening Maktabim"}
                </p>
              </div>
            </div>

            <div className="flex items-center gap-2.5">
              {user.role === "student" && progress ? (
                <div className="hidden sm:flex items-center gap-2 rounded-2xl border border-amber-200/80 bg-gradient-to-r from-amber-50 to-orange-50 px-3 py-1.5">
                  <span className="inline-flex items-center gap-1 text-xs font-extrabold text-amber-800">
                    <Sparkles className="h-3.5 w-3.5 text-amber-500" />
                    {progress.xp} XP · {progress.level}-daraja
                  </span>
                  <span className="h-3.5 w-px bg-amber-300" />
                  <span className="inline-flex items-center gap-1 text-xs font-extrabold text-orange-700">
                    <Flame className="h-3.5 w-3.5 text-orange-500" />
                    {progress.current_streak} kun
                  </span>
                </div>
              ) : null}

              {user.role === "student" ? (
                <Link
                  href="/safety#sos"
                  className="inline-flex items-center gap-1.5 rounded-2xl bg-rose-600 px-3 py-2 text-xs font-extrabold text-white shadow-sm transition hover:bg-rose-700"
                >
                  <ShieldAlert className="h-4 w-4" />
                  <span>SOS</span>
                </Link>
              ) : null}

              <NotificationBell />
            </div>
          </div>
        </header>

        <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6 lg:px-8">
          {children}
        </main>
      </div>
    </div>
  );
}
