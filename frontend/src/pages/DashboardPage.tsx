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
import { DemoBadge, PageHeading } from "../components/PageParts";
import { getLiveness } from "../services/health";
import styles from "./Dashboard.module.css";

const shortcuts = [
  {
    title: "Documents",
    text: "Browse your record library",
    path: "/documents",
    icon: FileText,
  },
  {
    title: "Obligations",
    text: "Review responsibilities",
    path: "/obligations",
    icon: ShieldCheck,
  },
  {
    title: "Assets",
    text: "Explore connected items",
    path: "/assets",
    icon: Layers3,
  },
  {
    title: "Actions",
    text: "View your next steps",
    path: "/actions",
    icon: CheckSquare2,
  },
];

export function DashboardPage() {
  const [connection, setConnection] = useState<
    "loading" | "online" | "offline"
  >("loading");
  useEffect(() => {
    const controller = new AbortController();
    getLiveness(controller.signal)
      .then(() => setConnection("online"))
      .catch(() => {
        if (!controller.signal.aborted) setConnection("offline");
      });
    return () => controller.abort();
  }, []);

  return (
    <>
      <PageHeading
        eyebrow="Personal workspace"
        title="Dashboard"
        description="Your personal administration overview."
      >
        <DemoBadge />
      </PageHeading>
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
          <Link to="/documents">
            Explore document library <ArrowRight size={16} />
          </Link>
        </div>
        <svg className={styles.orbit} viewBox="0 0 360 250" aria-hidden="true">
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
