import { useCallback, useEffect, useRef, useState } from "react";
import { Bell, BellOff, Check, CheckCheck, Inbox } from "lucide-react";
import notificationService from "../services/notificationService";
import { useToast } from "../hooks/useToast";
import { formatDateTime } from "../utils/formatters";

export default function NotificationBell() {
  const { showToast } = useToast();
  const [open, setOpen] = useState(false);
  const [notifications, setNotifications] = useState([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [prefsEnabled, setPrefsEnabled] = useState(true);
  const [loading, setLoading] = useState(false);
  const containerRef = useRef(null);

  const fetchUnreadCount = useCallback(async () => {
    try {
      const res = await notificationService.getUnreadCount();
      setUnreadCount(Number(res.data?.unread_count ?? 0));
    } catch {
      // ignore background poll errors
    }
  }, []);

  const loadNotifications = useCallback(async () => {
    setLoading(true);
    try {
      const [listRes, prefRes] = await Promise.all([
        notificationService.listNotifications({ limit: 15 }),
        notificationService.getPreferences().catch(() => null),
      ]);
      setNotifications(listRes.data?.notifications || []);
      setUnreadCount(Number(listRes.data?.unread_count ?? 0));
      if (prefRes?.data?.preferences) {
        setPrefsEnabled(Boolean(prefRes.data.preferences.enabled));
      }
    } catch (err) {
      showToast(err?.message || "Failed to load notifications", "error");
    } finally {
      setLoading(false);
    }
  }, [showToast]);

  useEffect(() => {
    fetchUnreadCount();
    const timer = setInterval(fetchUnreadCount, 15000);
    return () => clearInterval(timer);
  }, [fetchUnreadCount]);

  useEffect(() => {
    if (open) {
      loadNotifications();
    }
  }, [open, loadNotifications]);

  useEffect(() => {
    const handleOutside = (event) => {
      if (containerRef.current && !containerRef.current.contains(event.target)) {
        setOpen(false);
      }
    };
    document.addEventListener("mousedown", handleOutside);
    return () => document.removeEventListener("mousedown", handleOutside);
  }, []);

  const handleMarkAsRead = async (notif) => {
    if (notif.is_read) return;
    try {
      await notificationService.markAsRead(notif.notification_id);
      setNotifications((prev) =>
        prev.map((item) =>
          item.notification_id === notif.notification_id
            ? { ...item, is_read: true }
            : item
        )
      );
      setUnreadCount((c) => Math.max(0, c - 1));
    } catch (err) {
      showToast(err?.message || "Could not mark notification as read", "error");
    }
  };

  const handleMarkAllRead = async () => {
    try {
      await notificationService.markAllAsRead();
      setNotifications((prev) => prev.map((item) => ({ ...item, is_read: true })));
      setUnreadCount(0);
      showToast("All notifications marked as read", "info");
    } catch (err) {
      showToast(err?.message || "Could not mark all notifications as read", "error");
    }
  };

  const handleTogglePrefs = async () => {
    const nextEnabled = !prefsEnabled;
    try {
      await notificationService.updatePreferences({ enabled: nextEnabled });
      setPrefsEnabled(nextEnabled);
      showToast(
        nextEnabled ? "Notifications enabled" : "Notifications paused",
        "info"
      );
    } catch (err) {
      showToast(err?.message || "Failed to update notification preferences", "error");
    }
  };

  return (
    <div className="relative" ref={containerRef}>
      <button
        type="button"
        onClick={() => setOpen((prev) => !prev)}
        aria-label="Open notifications"
        className="relative inline-flex items-center justify-center h-9 w-9 rounded-xl border border-slate-200 hover:border-brand-300 bg-white text-navy-800 transition"
      >
        <Bell className="h-4 w-4 text-brand-500" />
        {unreadCount > 0 && (
          <span className="absolute -top-1.5 -right-1.5 min-w-[18px] h-[18px] px-1 rounded-full bg-brand-500 text-white text-[10px] font-extrabold flex items-center justify-center tabular-nums">
            {unreadCount > 99 ? "99+" : unreadCount}
          </span>
        )}
      </button>

      {open && (
        <div className="absolute right-0 mt-2 w-80 sm:w-96 bg-white border border-slate-200 rounded-2xl shadow-xl z-50 overflow-hidden">
          <div className="px-4 py-3 border-b border-slate-100 flex items-center justify-between gap-2 bg-slate-50/70">
            <div>
              <h3 className="text-sm font-extrabold text-navy-900">
                Notifications
              </h3>
              <p className="text-[11px] text-slate-500">
                {unreadCount} unread alert{unreadCount === 1 ? "" : "s"}
              </p>
            </div>
            <div className="flex items-center gap-1.5">
              {unreadCount > 0 && (
                <button
                  type="button"
                  onClick={handleMarkAllRead}
                  className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-brand-50 hover:bg-brand-100 text-brand-700 text-[11px] font-bold transition"
                >
                  <CheckCheck className="h-3 w-3" />
                  Mark all read
                </button>
              )}
              <button
                type="button"
                onClick={handleTogglePrefs}
                title={prefsEnabled ? "Pause alerts" : "Resume alerts"}
                className={`p-1.5 rounded-lg border text-xs transition ${
                  prefsEnabled
                    ? "border-slate-200 text-slate-600 hover:bg-slate-100"
                    : "border-amber-200 bg-amber-50 text-amber-700"
                }`}
              >
                {prefsEnabled ? (
                  <Bell className="h-3.5 w-3.5" />
                ) : (
                  <BellOff className="h-3.5 w-3.5" />
                )}
              </button>
            </div>
          </div>

          <div className="max-h-80 overflow-y-auto divide-y divide-slate-100">
            {loading ? (
              <div className="p-6 text-center text-xs text-slate-500">
                Loading notifications...
              </div>
            ) : notifications.length === 0 ? (
              <div className="p-6 text-center space-y-2">
                <Inbox className="h-7 w-7 text-slate-300 mx-auto" />
                <p className="text-xs font-bold text-navy-900">
                  No notifications yet
                </p>
                <p className="text-[11px] text-slate-500">
                  Order and delivery updates will appear here.
                </p>
              </div>
            ) : (
              notifications.map((notif) => (
                <div
                  key={notif.notification_id}
                  className={`p-3.5 transition ${
                    notif.is_read ? "bg-white" : "bg-brand-50/40"
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <div className="flex items-center gap-1.5">
                        {!notif.is_read && (
                          <span className="h-2 w-2 rounded-full bg-brand-500 shrink-0" />
                        )}
                        <p className="text-xs font-bold text-navy-900 truncate">
                          {notif.title}
                        </p>
                      </div>
                      <p className="text-xs text-slate-600 mt-0.5 leading-snug">
                        {notif.message}
                      </p>
                      <p className="text-[10px] text-slate-400 mt-1">
                        {formatDateTime(notif.created_at)}
                      </p>
                    </div>
                    {!notif.is_read && (
                      <button
                        type="button"
                        onClick={() => handleMarkAsRead(notif)}
                        className="p-1 rounded-lg text-slate-400 hover:text-brand-600 hover:bg-brand-50 shrink-0"
                        title="Mark as read"
                        aria-label={`Mark ${notif.title} as read`}
                      >
                        <Check className="h-3.5 w-3.5" />
                      </button>
                    )}
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      )}
    </div>
  );
}
