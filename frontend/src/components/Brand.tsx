import styles from "./Brand.module.css";

export function BrandMark() {
  return (
    <svg className={styles.mark} viewBox="0 0 40 40" aria-hidden="true">
      <rect width="40" height="40" rx="12" fill="currentColor" />
      <path d="M10 24.5 19.5 9l10.2 15.5h-6.1l-4.1-6.8-4.1 6.8z" fill="white" />
      <path
        d="M15.2 28h10"
        stroke="#b7c5ff"
        strokeWidth="2.5"
        strokeLinecap="round"
      />
    </svg>
  );
}

export function Brand() {
  return (
    <span className={styles.brand}>
      <BrandMark />
      <span className={styles.word}>
        Life<span>OS</span>
      </span>
    </span>
  );
}
