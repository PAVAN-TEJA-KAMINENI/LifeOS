import type { ReactNode } from "react";
import styles from "./PageParts.module.css";

export function PageHeading({
  eyebrow,
  title,
  description,
  children,
}: {
  eyebrow: string;
  title: string;
  description: string;
  children?: ReactNode;
}) {
  return (
    <div className={styles.heading}>
      <div>
        <div className={styles.eyebrow}>{eyebrow}</div>
        <h1>{title}</h1>
        <p>{description}</p>
      </div>
      {children}
    </div>
  );
}

export function DemoBadge() {
  return (
    <span className={styles.demo}>
      <span />
      Demo workspace
    </span>
  );
}

export function EmptyState({
  title,
  children,
}: {
  title: string;
  children: ReactNode;
}) {
  return (
    <div className={styles.empty}>
      <div className={styles.emptyIcon}>◇</div>
      <h2>{title}</h2>
      <p>{children}</p>
    </div>
  );
}
