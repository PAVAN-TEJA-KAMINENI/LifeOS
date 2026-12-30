import { Link } from "react-router-dom";
import { LockKeyhole } from "lucide-react";
import { useAuth } from "../app/auth";
import styles from "../pages/Workspace.module.css";

export function AuthGate({ children }: { children: React.ReactNode }) {
  const { status } = useAuth();
  if (status === "loading") {
    return (
      <section className={styles.panel}>
        <p className={styles.itemMeta}>Checking session…</p>
      </section>
    );
  }
  if (status === "unauthenticated") {
    return (
      <section className={styles.panel}>
        <div className={styles.row}>
          <LockKeyhole size={20} />
          <div className={styles.itemMain}>
            <div className={styles.itemTitle}>Sign in to access your data</div>
            <p className={styles.itemMeta}>
              Your documents, assets, obligations, and history are private to
              your account.
            </p>
          </div>
          <Link className={`${styles.btn} ${styles.btnPrimary}`} to="/login">
            Sign in
          </Link>
          <Link className={styles.btn} to="/register">
            Create account
          </Link>
        </div>
      </section>
    );
  }
  return <>{children}</>;
}

export function StatusBadge({ value }: { value: string }) {
  const variant =
    value === "verified" ||
    value === "approved" ||
    value === "completed" ||
    value === "ready" ||
    value === "accepted" ||
    value === "sent"
      ? styles.badgeOk
      : value === "overdue" || value === "failed" || value === "rejected"
        ? styles.badgeDanger
        : value === "due_soon" ||
            value === "needs_review" ||
            value === "needs_more_info" ||
            value === "pending" ||
            value === "awaiting_verification"
          ? styles.badgeWarn
          : value === "cancelled" ||
              value === "superseded" ||
              value === "skipped" ||
              value === "archived"
            ? styles.badgeMuted
            : "";
  return (
    <span className={`${styles.badge} ${variant}`}>
      {value.replaceAll("_", " ")}
    </span>
  );
}
