"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  Bell,
  Check,
  CheckCheck,
  RefreshCw,
  Sparkles,
} from "lucide-react";
import { apiRequest } from "@/lib/api";
import { formatDateTimeUz } from "@/lib/format";
import type { NotificationItem, NotificationListResponse } from "@/lib/types";
import { useToast } from "@/components/providers/ToastProvider";

export function NotificationBell() {
  const { pushToast } = useToast();
  const [open, setOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const [unreadCount, setUnreadCount] = useState(0);
  const [items, setItems] = useState<NotificationItem[]>([]);
  const panelRef = useRef<HTMLDivElement>(null);

  const loadNotifications = useCallback(async (silent = false) => {
    if (!silent) setLoading(true);
    try {
      const data = await apiRequest<NotificationListResponse>("/api/v1/notifications", {
        query: { limit: 25 },
      });
      setUnreadCount(data.unread_count);
      setItems(data.items);
    } catch {
      // Keep previous list if polling encounters a temporary error
    } finally {
      if (!silent) setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadNotifications(true);
    const interval = window.setInterval(() => {
      loadNotifications(true);
    }, 30000);
    return () => window.clearInterval(interval);
  }, [loadNotifications]);

  useEffect(() => {
    const onOutsideClick = (event: MouseEvent) => {
      if (panelRef.current && !panelRef.current.contains(event.target as Node)) {
        setOpen(false);
      }
    };
    if (open) {
      document.addEventListener("mousedown", onOutsideClick);
      loadNotifications(false);
    }
    return () => document.removeEventListener("mousedown", onOutsideClick);
  }, [open, loadNotifications]);

  const markSingleRead = async (notificationId: number) => {
    try {
      const updated = await apiRequest<NotificationItem>(
        `/api/v1/notifications/${notificationId}/read`,
        { method: "POST" }
      );
      setItems((prev) =>
        prev.map((item) => (item.id === notificationId ? updated : item))
      );
      setUnreadCount((prev) => Math.max(0, prev - 1));
    } catch (err) {
      pushToast(
        "error",
        "Xabarnomani belgilashda xatolik",
        err instanceof Error ? err.message : undefined
      );
    }
  };

  const markAllRead = async () => {
    try {
      await apiRequest<{ marked_read: number }>("/api/v1/notifications/read-all", {
        method: "POST",
      });
      setItems((prev) => prev.map((item) => ({ ...item, is_read: true })));
      setUnreadCount(0);
      pushToast("success", "Barcha bildirishnomalar o‘qildi");
    } catch (err) {
      pushToast(
        "error",
        "Xatolik yuz berdi",
        err instanceof Error ? err.message : undefined
      );
    }
  };

  const priorityTone = (priority: NotificationItem["priority"]) => {
    if (priority === "critical") return "border-l-4 border-l-rose-600 bg-rose-50/70";
    if (priority === "high") return "border-l-4 border-l-amber-500 bg-amber-50/50";
    return "border-l-4 border-l-indigo-500 bg-white";
  };

  return (
    <div className="relative" ref={panelRef}>
      <button
        type="button"
        onClick={() => setOpen((prev) => !prev)}
        aria-label="Bildirishnomalar"
        className="relative flex h-10 w-10 items-center justify-center rounded-2xl border border-slate-200/80 bg-white text-slate-700 shadow-sm transition hover:border-indigo-300 hover:text-indigo-600"
      >
        <Bell className="h-5 w-5" />
        {unreadCount > 0 ? (
          <span className="absolute -right-1 -top-1 flex h-5 min-w-[20px] items-center justify-center rounded-full bg-rose-600 px-1 text-[11px] font-bold text-white shadow">
            {unreadCount > 99 ? "99+" : unreadCount}
          </span>
        ) : null}
      </button>

      {open ? (
        <div className="absolute right-0 mt-2.5 w-[min(92vw,400px)] overflow-hidden rounded-3xl border border-slate-200 bg-white shadow-2xl z-50">
          <div className="flex items-center justify-between border-b border-slate-100 bg-slate-50/80 px-4 py-3.5">
            <div>
              <h3 className="text-sm font-bold text-slate-900">Bildirishnomalar</h3>
              <p className="text-xs text-slate-500">
                {unreadCount > 0
                  ? `${unreadCount} ta o‘qilmagan xabar`
                  : "Barcha xabarlar o‘qilgan"}
              </p>
            </div>
            <div className="flex items-center gap-1.5">
              <button
                type="button"
                onClick={() => loadNotifications(false)}
                className="rounded-xl p-2 text-slate-500 hover:bg-white hover:text-indigo-600"
                title="Yangilash"
              >
                <RefreshCw className={`h-4 w-4 ${loading ? "animate-spin" : ""}`} />
              </button>
              {unreadCount > 0 ? (
                <button
                  type="button"
                  onClick={markAllRead}
                  className="inline-flex items-center gap-1 rounded-xl bg-indigo-50 px-2.5 py-1.5 text-xs font-semibold text-indigo-700 hover:bg-indigo-100"
                >
                  <CheckCheck className="h-3.5 w-3.5" />
                  Barchasi
                </button>
              ) : null}
            </div>
          </div>

          <div className="max-h-[420px] divide-y divide-slate-100 overflow-y-auto">
            {items.length === 0 ? (
              <div className="px-6 py-10 text-center">
                <Sparkles className="mx-auto h-7 w-7 text-slate-300" />
                <p className="mt-2 text-sm font-semibold text-slate-700">
                  Hozircha bildirishnomalar yo‘q
                </p>
                <p className="mt-1 text-xs text-slate-500">
                  Yangi baholar, yulduzchalar va maktab xabarlari shu yerda ko‘rinadi.
                </p>
              </div>
            ) : (
              items.map((item) => (
                <div
                  key={item.id}
                  className={`p-4 transition ${
                    item.is_read ? "bg-white/60 opacity-75" : priorityTone(item.priority)
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex items-start gap-2">
                      {item.priority === "critical" ? (
                        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
                      ) : null}
                      <p className="text-sm font-bold text-slate-900">{item.title}</p>
                    </div>
                    {!item.is_read ? (
                      <button
                        type="button"
                        onClick={() => markSingleRead(item.id)}
                        className="shrink-0 rounded-lg bg-slate-100 p-1 text-slate-600 hover:bg-indigo-100 hover:text-indigo-700"
                        title="O‘qilgan deb belgilash"
                      >
                        <Check className="h-3.5 w-3.5" />
                      </button>
                    ) : null}
                  </div>
                  <p className="mt-1 text-xs leading-5 text-slate-600">{item.message}</p>
                  <p className="mt-1.5 text-[11px] font-medium text-slate-400">
                    {formatDateTimeUz(item.created_at)}
                  </p>
                </div>
              ))
            )}
          </div>
        </div>
      ) : null}
    </div>
  );
}
