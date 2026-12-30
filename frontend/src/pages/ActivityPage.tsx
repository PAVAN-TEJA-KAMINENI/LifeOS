import { useCallback, useEffect, useState } from "react";
import { useAuth } from "../app/auth";
import { AuthGate, StatusBadge } from "../components/AuthGate";
import { EmptyState, PageHeading } from "../components/PageParts";
import { apiClient, ApiError } from "../services/api";
import type {
  ActivityItemRead,
  NotificationRead,
  PageResponse,
} from "../types/api";
import ws from "./Workspace.module.css";

export function ActivityPage() {
  const { status } = useAuth();
  const [tab, setTab] = useState<"activity" | "notifications">("activity");
  const [activity, setActivity] = useState<ActivityItemRead[]>([]);
  const [notifications, setNotifications] = useState<NotificationRead[]>([]);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (status !== "authenticated") return;
    setError(null);
    try {
      const [actPage, notifPage] = await Promise.all([
        apiClient.get<PageResponse<ActivityItemRead>>(
          "/api/v1/dashboard/activity?limit=50",
        ),
        apiClient.get<PageResponse<NotificationRead>>(
          "/api/v1/notifications?limit=50",
        ),
      ]);
      setActivity(actPage.items);
      setNotifications(notifPage.items);
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : "Failed to load activity.",
      );
    }
  }, [status]);

  useEffect(() => {
    void load();
  }, [load]);

  async function markRead(id: string) {
    setError(null);
    try {
      await apiClient.post(`/api/v1/notifications/${id}/read`);
      await load();
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Failed to mark notification read.",
      );
    }
  }

  return (
    <>
      <PageHeading
        eyebrow="History & alerts"
        title="Activity"
        description="Audit history of workspace events and in-app notifications."
      />
      <AuthGate>
        {error && <div className={ws.error}>{error}</div>}
        <div className={ws.tabs}>
          <button
            className={`${ws.tab} ${tab === "activity" ? ws.tabActive : ""}`}
            onClick={() => setTab("activity")}
          >
            Activity log ({activity.length})
          </button>
          <button
            className={`${ws.tab} ${tab === "notifications" ? ws.tabActive : ""}`}
            onClick={() => setTab("notifications")}
          >
            Notifications ({notifications.filter((n) => !n.read_at).length}{" "}
            unread)
          </button>
        </div>

        {tab === "activity" ? (
          <section className={ws.panel}>
            {activity.length === 0 ? (
              <EmptyState title="No activity yet">
                Consequential changes will be recorded here automatically.
              </EmptyState>
            ) : (
              <div className={ws.list}>
                {activity.map((event) => (
                  <div key={event.id} className={ws.item}>
                    <div className={ws.itemMain}>
                      <div className={ws.itemTitle}>{event.action}</div>
                      <div className={ws.itemMeta}>
                        {event.entity_type} ·{" "}
                        {new Date(event.occurred_at).toLocaleString()}
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>
        ) : (
          <section className={ws.panel}>
            {notifications.length === 0 ? (
              <EmptyState title="No notifications">
                Scheduled in-app reminders will appear here when delivered.
              </EmptyState>
            ) : (
              <div className={ws.list}>
                {notifications.map((n) => (
                  <div key={n.id} className={ws.item}>
                    <div className={ws.itemMain}>
                      <div className={ws.itemTitle}>{n.title}</div>
                      <div className={ws.itemMeta}>
                        {n.body} · {new Date(n.created_at).toLocaleString()}
                      </div>
                    </div>
                    <StatusBadge value={n.read_at ? "read" : "pending"} />
                    {!n.read_at && (
                      <button
                        className={ws.btn}
                        onClick={() => void markRead(n.id)}
                      >
                        Mark read
                      </button>
                    )}
                  </div>
                ))}
              </div>
            )}
          </section>
        )}
      </AuthGate>
    </>
  );
}
