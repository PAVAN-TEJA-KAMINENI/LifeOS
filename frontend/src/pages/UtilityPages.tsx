import { useState } from "react";
import { Link } from "react-router-dom";
import { ArrowLeft, Settings2 } from "lucide-react";
import { DemoBadge, EmptyState, PageHeading } from "../components/PageParts";
import styles from "./Utility.module.css";

export function SettingsPage() {
  const [section, setSection] = useState<"Workspace" | "Account">("Workspace");
  return (
    <>
      <PageHeading
        eyebrow="Personal workspace"
        title="Settings"
        description="Workspace preferences and account details."
      >
        <DemoBadge />
      </PageHeading>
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
        <EmptyState
          title={
            section === "Workspace"
              ? "Workspace preferences"
              : "Account settings"
          }
        >
          {section === "Workspace"
            ? "Preferences will be available when workspace settings are implemented."
            : "Account settings will be available with authentication."}
        </EmptyState>
      </section>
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
