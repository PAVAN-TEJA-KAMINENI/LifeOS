import { useEffect, useRef, useState } from "react";
import {
  Link,
  NavLink,
  Outlet,
  useLocation,
  useNavigate,
} from "react-router-dom";
import {
  ChevronDown,
  ChevronsLeft,
  ChevronsRight,
  Menu,
  Search,
  X,
} from "lucide-react";
import { Brand, BrandMark } from "../components/Brand";
import { navigation } from "../app/navigation";
import styles from "./AppLayout.module.css";

export function AppLayout() {
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [searchOpen, setSearchOpen] = useState(false);
  const [query, setQuery] = useState("");
  const input = useRef<HTMLInputElement>(null);
  const searchButton = useRef<HTMLButtonElement>(null);
  const location = useLocation();
  const navigate = useNavigate();
  const current =
    navigation.find((item) => item.path === location.pathname)?.label ?? "Page";

  useEffect(() => {
    const handleKey = (event: KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setQuery("");
        setSearchOpen(true);
      }
      if (event.key === "Escape") {
        setSearchOpen(false);
        setMobileOpen(false);
      }
    };
    window.addEventListener("keydown", handleKey);
    return () => window.removeEventListener("keydown", handleKey);
  }, []);

  useEffect(() => {
    if (searchOpen) input.current?.focus();
  }, [searchOpen]);

  function closeSearch() {
    setSearchOpen(false);
    searchButton.current?.focus();
  }

  const results = navigation.filter((item) =>
    item.label.toLowerCase().includes(query.toLowerCase()),
  );

  return (
    <div className={`${styles.shell} ${collapsed ? styles.collapsed : ""}`}>
      {mobileOpen && (
        <button
          className={styles.scrim}
          aria-label="Close navigation"
          onClick={() => setMobileOpen(false)}
        />
      )}
      <aside
        className={`${styles.sidebar} ${mobileOpen ? styles.mobileOpen : ""}`}
        aria-label="Main navigation"
      >
        <div className={styles.brandRow}>
          <span className={styles.brandFull}>
            <Brand />
          </span>
          <span className={styles.brandMini}>
            <BrandMark />
          </span>
          <button
            className={styles.mobileClose}
            aria-label="Close navigation"
            onClick={() => setMobileOpen(false)}
          >
            <X size={19} />
          </button>
        </div>
        <div className={styles.navLabel}>WORKSPACE</div>
        <nav className={styles.nav}>
          {navigation.map(({ label, path, icon: Icon }) => (
            <NavLink
              key={path}
              to={path}
              end={path === "/"}
              title={collapsed ? label : undefined}
              onClick={() => setMobileOpen(false)}
              className={({ isActive }) =>
                `${styles.navLink} ${isActive ? styles.active : ""}`
              }
            >
              <Icon size={19} strokeWidth={1.8} aria-hidden="true" />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>
        <div className={styles.sidebarBottom}>
          <div className={styles.workspace}>
            <span className={styles.workspaceDot} />
            <span>Personal workspace</span>
          </div>
          <button
            className={styles.collapse}
            onClick={() => setCollapsed(!collapsed)}
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          >
            {collapsed ? (
              <ChevronsRight size={18} />
            ) : (
              <>
                <ChevronsLeft size={18} />
                <span>Collapse sidebar</span>
              </>
            )}
          </button>
        </div>
      </aside>
      <div className={styles.body}>
        <header className={styles.header}>
          <button
            className={styles.menuButton}
            aria-label="Open navigation"
            onClick={() => setMobileOpen(true)}
          >
            <Menu size={21} />
          </button>
          <div className={styles.breadcrumb}>
            <span>Workspace</span>
            <span className={styles.slash}>/</span>
            <strong>{current}</strong>
          </div>
          <div className={styles.headerActions}>
            <button
              ref={searchButton}
              aria-label="Search workspace"
              className={styles.searchButton}
              onClick={() => {
                setQuery("");
                setSearchOpen(true);
              }}
            >
              <Search size={17} />
              <span>Search workspace</span>
              <kbd>⌘ K</kbd>
            </button>
            <details className={styles.profile}>
              <summary>
                <span className={styles.avatar}>P</span>
                <span className={styles.profileName}>Personal</span>
                <ChevronDown size={15} />
              </summary>
              <div
                className={styles.profileMenu}
                onClick={(event) => {
                  event.currentTarget
                    .closest("details")
                    ?.removeAttribute("open");
                }}
              >
                <span className={styles.menuCaption}>Workspace menu</span>
                <Link to="/settings">Settings</Link>
                <Link to="/login">Login preview</Link>
                <Link to="/register">Registration preview</Link>
              </div>
            </details>
          </div>
        </header>
        <main className={styles.main}>
          <Outlet />
        </main>
      </div>
      {searchOpen && (
        <div
          className={styles.overlay}
          onMouseDown={(event) => {
            if (event.target === event.currentTarget) closeSearch();
          }}
        >
          <section
            className={styles.dialog}
            role="dialog"
            aria-modal="true"
            aria-label="Search workspace"
          >
            <div className={styles.dialogInput}>
              <Search size={20} />
              <input
                ref={input}
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                placeholder="Find a workspace page…"
              />
              <button onClick={closeSearch} aria-label="Close search">
                <X size={18} />
              </button>
            </div>
            <div className={styles.resultLabel}>PAGES</div>
            <div className={styles.results}>
              {results.map(({ label, path, icon: Icon }) => (
                <button
                  key={path}
                  onClick={() => {
                    navigate(path);
                    closeSearch();
                  }}
                >
                  <Icon size={17} />
                  {label}
                  <span>↗</span>
                </button>
              ))}
              {results.length === 0 && (
                <p>No matching pages. Try a different search.</p>
              )}
            </div>
            <div className={styles.dialogHint}>
              Search navigation · Esc to close
            </div>
          </section>
        </div>
      )}
    </div>
  );
}
