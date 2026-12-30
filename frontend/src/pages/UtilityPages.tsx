import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowLeft, Settings2 } from "lucide-react";
import { useAuth } from "../app/auth";
import { AuthGate } from "../components/AuthGate";
import { PageHeading } from "../components/PageParts";
import { apiClient, ApiError } from "../services/api";
import type { UserSettingsRead } from "../types/api";
import styles from "./Utility.module.css";
import ws from "./Workspace.module.css";

export function SettingsPage() {
  const { user, status, refresh, logout } = useAuth();
  const [section, setSection] = useState<"Workspace" | "Account">("Workspace");
  const [displayName, setDisplayName] = useState("");
  const [timezone, setTimezone] = useState("Asia/Kolkata");
  const [locale, setLocale] = useState("en-IN");
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    if (user) setDisplayName(user.display_name ?? "");
  }, [user]);

  useEffect(() => {
    if (status !== "authenticated") return;
    apiClient
      .get<UserSettingsRead>("/api/v1/users/me/settings")
      .then((s) => {
        setTimezone(s.timezone);
        setLocale(s.locale);
      })
      .catch(() => undefined);
  }, [status]);

  async function saveWorkspace(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setNotice(null);
    try {
      await apiClient.patch("/api/v1/users/me/settings", { timezone, locale });
      setNotice("Workspace settings saved.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Save failed.");
    }
  }

  async function saveAccount(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setNotice(null);
    try {
      await apiClient.patch("/api/v1/users/me", {
        display_name: displayName.trim() || null,
      });
      await refresh();
      setNotice("Profile updated.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Save failed.");
    }
  }

  return (
    <>
      <PageHeading
        eyebrow="Personal workspace"
        title="Settings"
        description="Workspace preferences and account details."
      />
      <AuthGate>
        {error && <div className={ws.error}>{error}</div>}
        {notice && <div className={ws.notice}>{notice}</div>}
        <section className={styles.panel}>
          <div className={styles.tabs}>
            {(["Workspace", "Account"] as const).map((item) => (
              <button
                key={item}
                aria-pressed={section === item}
                onClick={() => setSection(item)}
              >
                {item}
              </button>
            ))}
          </div>
          {section === "Workspace" ? (
            <form onSubmit={(e) => void saveWorkspace(e)}>
              <div className={ws.formGrid}>
                <label className={ws.field}>
                  IANA Timezone
                  <input
                    required
                    value={timezone}
                    onChange={(e) => setTimezone(e.target.value)}
                  />
                </label>
                <label className={ws.field}>
                  Locale
                  <input
                    required
                    value={locale}
                    onChange={(e) => setLocale(e.target.value)}
                  />
                </label>
              </div>
              <div className={ws.row} style={{ marginTop: 14 }}>
                <button className={`${ws.btn} ${ws.btnPrimary}`} type="submit">
                  Save preferences
                </button>
              </div>
            </form>
          ) : (
            <form onSubmit={(e) => void saveAccount(e)}>
              <div className={ws.formGrid}>
                <label className={ws.field}>
                  Email
                  <input value={user?.email ?? ""} disabled />
                </label>
                <label className={ws.field}>
                  Display name
                  <input
                    value={displayName}
                    onChange={(e) => setDisplayName(e.target.value)}
                  />
                </label>
              </div>
              <div className={ws.row} style={{ marginTop: 14 }}>
                <button className={`${ws.btn} ${ws.btnPrimary}`} type="submit">
                  Save profile
                </button>
                <button
                  className={`${ws.btn} ${ws.btnDanger}`}
                  type="button"
                  onClick={() => void logout()}
                >
                  Sign out
                </button>
              </div>
            </form>
          )}
        </section>
      </AuthGate>
    </>
  );
}

export function NotFoundPage() {
  return (
    <section className={styles.panel}>
      <div className={styles.notFound}>
        <Settings2 size={24} />
        <div className={styles.code}>404 · PAGE NOT FOUND</div>
        <h1>This page isn’t here</h1>
        <p>
          The address may have changed. Return to your workspace to continue.
        </p>
        <Link to="/">
          <ArrowLeft size={16} />
          Back to dashboard
        </Link>
      </div>
    </section>
  );
}
