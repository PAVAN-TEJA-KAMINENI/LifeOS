import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowRight,
  ArrowUpRight,
  CheckSquare2,
  FileText,
  Layers3,
  ShieldCheck,
} from "lucide-react";
import { useAuth } from "../app/auth";
import { PageHeading } from "../components/PageParts";
import { apiClient, ApiError } from "../services/api";
import { getLiveness } from "../services/health";
import type {
  ActivityItemRead,
  DashboardSummaryRead,
  PageResponse,
} from "../types/api";
import styles from "./Dashboard.module.css";
import ws from "./Workspace.module.css";

const shortcuts = [
  {
    title: "Documents",
    text: "Upload, version, and review extracted fields",
    path: "/documents",
    icon: FileText,
  },
  {
    title: "Obligations",
    text: "Track responsibilities, suggestions, and schedules",
    path: "/obligations",
    icon: ShieldCheck,
  },
  {
    title: "Assets",
    text: "Connect records to vehicles, homes, and policies",
    path: "/assets",
    icon: Layers3,
  },
  {
    title: "Actions",
    text: "Follow ordered checklists and dependencies",
    path: "/actions",
    icon: CheckSquare2,
  },
];

export function DashboardPage() {
  const { user, status } = useAuth();
  const [connection, setConnection] = useState<
    "loading" | "online" | "offline"
  >("loading");
  const [summary, setSummary] = useState<DashboardSummaryRead | null>(null);
  const [activity, setActivity] = useState<ActivityItemRead[]>([]);
  const [dataError, setDataError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    getLiveness(controller.signal)
      .then(() => setConnection("online"))
      .catch(() => {
        if (!controller.signal.aborted) setConnection("offline");
      });
    return () => controller.abort();
  }, []);

  useEffect(() => {
    if (status !== "authenticated") {
      setSummary(null);
      setActivity([]);
      return;
    }
    const controller = new AbortController();
    setDataError(null);
    Promise.all([
      apiClient.get<DashboardSummaryRead>(
        "/api/v1/dashboard/summary",
        controller.signal,
      ),
      apiClient.get<PageResponse<ActivityItemRead>>(
        "/api/v1/dashboard/activity?limit=5",
        controller.signal,
      ),
    ])
      .then(([sum, act]) => {
        setSummary(sum);
        setActivity(act.items);
      })
      .catch((err) => {
        if (!controller.signal.aborted) {
          setDataError(
            err instanceof ApiError
              ? err.message
              : "Failed to load dashboard summary.",
          );
        }
      });
    return () => controller.abort();
  }, [status]);

  return (
    <>
      <PageHeading
        eyebrow="Personal workspace"
        title="Dashboard"
        description={
          user
            ? `Welcome back, ${user.display_name ?? user.email}.`
            : "Your personal administration overview."
        }
      >
        {status === "unauthenticated" && (
          <Link className={`${ws.btn} ${ws.btnPrimary}`} to="/login">
            Sign in
          </Link>
        )}
      </PageHeading>

      {dataError && <div className={ws.error}>{dataError}</div>}

      {summary ? (
        <section className={ws.statsGrid} aria-label="Workspace summary">
          <div className={ws.statCard}>
            <div className={ws.statLabel}>Documents</div>
            <div className={ws.statValue}>{summary.documents_total}</div>
            <div className={ws.statHint}>
              {summary.documents_needs_review} need review
            </div>
          </div>
          <div className={ws.statCard}>
            <div className={ws.statLabel}>Pending suggestions</div>
            <div className={ws.statValue}>{summary.pending_suggestions}</div>
            <div className={ws.statHint}>Awaiting approval</div>
          </div>
          <div className={ws.statCard}>
            <div className={ws.statLabel}>Active obligations</div>
            <div className={ws.statValue}>{summary.obligations_active}</div>
            <div className={ws.statHint}>
              {summary.obligations_overdue} overdue ·{" "}
              {summary.obligations_due_soon} due soon
            </div>
          </div>
          <div className={ws.statCard}>
            <div className={ws.statLabel}>Open actions</div>
            <div className={ws.statValue}>{summary.actions_open}</div>
            <div className={ws.statHint}>
              {summary.notifications_unread} unread alerts
            </div>
          </div>
        </section>
      ) : (
        <section className={styles.hero} aria-labelledby="hero-title">
          <div className={styles.heroText}>
            <div className={styles.heroLabel}>
              <span />
              WORKSPACE OVERVIEW
            </div>
            <h2 id="hero-title">
              A clearer view of
              <br />
              life’s details.
            </h2>
            <p>
              Bring records, responsibilities and next steps together in one
              organized workspace.
            </p>
            <Link to={user ? "/documents" : "/login"}>
              {user ? "Explore document library" : "Sign in to get started"}{" "}
              <ArrowRight size={16} />
            </Link>
          </div>
          <svg
            className={styles.orbit}
            viewBox="0 0 360 250"
            aria-hidden="true"
          >
            <g fill="none" stroke="#a9a6ff" strokeWidth="1.2" opacity=".65">
              <ellipse
                cx="200"
                cy="125"
                rx="140"
                ry="48"
                transform="rotate(-30 200 125)"
              />
              <ellipse
                cx="200"
                cy="125"
                rx="140"
                ry="48"
                transform="rotate(30 200 125)"
              />
              <ellipse
                cx="200"
                cy="125"
                rx="125"
                ry="48"
                transform="rotate(90 200 125)"
              />
              <circle cx="200" cy="125" r="83" strokeDasharray="3 7" />
            </g>
            <circle cx="200" cy="125" r="22" fill="#8177f1" />
            <path d="M189 130l11-18 11 18h-7l-4-7-4 7z" fill="white" />
            <circle cx="84" cy="86" r="5" fill="#c5bdff" />
            <circle cx="294" cy="183" r="6" fill="#c5bdff" />
            <circle cx="201" cy="24" r="4" fill="#c5bdff" />
          </svg>
        </section>
      )}

      {summary && (
        <section className={ws.panel}>
          <h2 className={ws.sectionTitle}>Upcoming responsibilities</h2>
          {(summary.upcoming ?? []).length === 0 ? (
            <p className={ws.itemMeta}>No upcoming responsibilities yet.</p>
          ) : (
            <div className={ws.list}>
              {(summary.upcoming ?? []).map((item) => (
                <Link
                  className={ws.item}
                  key={item.id}
                  to={`/obligations/${item.id}`}
                >
                  <div className={ws.itemMain}>
                    <div className={ws.itemTitle}>{item.title}</div>
                    <div className={ws.itemMeta}>
                      Due {item.due_date}
                      {item.amount
                        ? ` · ${item.currency ?? ""} ${item.amount}`
                        : ""}
                    </div>
                  </div>
                  <ArrowUpRight size={16} />
                </Link>
              ))}
            </div>
          )}
        </section>
      )}
      <section className={styles.section}>
        <div className={styles.sectionHeading}>
          <div>
            <h2>Workspace areas</h2>
            <p>Navigate your connected workspace.</p>
          </div>
        </div>
        <div className={styles.grid}>
          {shortcuts.map(({ title, text, path, icon: Icon }) => (
            <Link className={styles.card} key={path} to={path}>
              <div className={styles.cardTop}>
                <span className={styles.icon}>
                  <Icon size={21} />
                </span>
                <ArrowUpRight size={17} />
              </div>
              <h3>{title}</h3>
              <p>{text}</p>
            </Link>
          ))}
        </div>
      </section>

      {activity.length > 0 && (
        <section className={ws.panel}>
          <div className={ws.toolbar}>
            <h2 className={ws.sectionTitle}>Recent activity</h2>
            <Link className={ws.link} to="/activity">
              View all
            </Link>
          </div>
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
        </section>
      )}

      <section className={styles.connection}>
        <div>
          <h2>Workspace connection</h2>
          <p>Local API health check</p>
        </div>
        {connection === "loading" ? (
          <span className={styles.skeleton} aria-label="Checking connection" />
        ) : (
          <span
            className={connection === "online" ? styles.online : styles.offline}
          >
            <i />
            {connection === "online" ? "API connected" : "API unavailable"}
          </span>
        )}
      </section>
    </>
  );
}
