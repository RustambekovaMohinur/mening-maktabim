import React from "react";

interface StatCardProps {
  label: string;
  value: string | number;
  sublabel?: string;
  icon: React.ReactNode;
  accent?: "indigo" | "emerald" | "amber" | "rose" | "sky" | "violet";
}

const ACCENT_MAP = {
  indigo: "from-indigo-500/12 to-indigo-500/0 border-indigo-200/70 text-indigo-700 bg-indigo-50",
  emerald: "from-emerald-500/12 to-emerald-500/0 border-emerald-200/70 text-emerald-700 bg-emerald-50",
  amber: "from-amber-500/12 to-amber-500/0 border-amber-200/70 text-amber-700 bg-amber-50",
  rose: "from-rose-500/12 to-rose-500/0 border-rose-200/70 text-rose-700 bg-rose-50",
  sky: "from-sky-500/12 to-sky-500/0 border-sky-200/70 text-sky-700 bg-sky-50",
  violet: "from-violet-500/12 to-violet-500/0 border-violet-200/70 text-violet-700 bg-violet-50",
};

export function StatCard({
  label,
  value,
  sublabel,
  icon,
  accent = "indigo",
}: StatCardProps) {
  const accentParts = ACCENT_MAP[accent].split(" ");
  const gradient = `${accentParts[0]} ${accentParts[1]}`;
  const border = accentParts[2];
  const iconTone = `${accentParts[3]} ${accentParts[4]}`;

  return (
    <div
      className={`relative overflow-hidden rounded-3xl border ${border} bg-white/90 p-5 shadow-glass backdrop-blur-sm transition hover:-translate-y-0.5`}
    >
      <div className={`pointer-events-none absolute inset-0 bg-gradient-to-br ${gradient}`} />
      <div className="relative flex items-start justify-between gap-3">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
            {label}
          </p>
          <p className="mt-2 text-2xl font-extrabold tracking-tight text-slate-900 sm:text-3xl">
            {value}
          </p>
          {sublabel ? (
            <p className="mt-1 text-xs font-medium text-slate-500">{sublabel}</p>
          ) : null}
        </div>
        <div className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl ${iconTone}`}>
          {icon}
        </div>
      </div>
    </div>
  );
}
