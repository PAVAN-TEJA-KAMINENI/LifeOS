import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ArrowLeft, ArrowRight, LockKeyhole } from "lucide-react";
import { useAuth } from "../app/auth";
import { Brand } from "../components/Brand";
import { apiClient, ApiError } from "../services/api";
import styles from "./Auth.module.css";

export function AuthPage({ mode }: { mode: "login" | "register" }) {
  const [displayName, setDisplayName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const { login, register } = useAuth();
  const navigate = useNavigate();
  const isLogin = mode === "login";

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      if (isLogin) {
        await login(email, password);
      } else {
        await register(email, password, displayName);
      }
      navigate("/");
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Authentication failed. Please try again.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  async function handleGoogle() {
    setError(null);
    try {
      const result = await apiClient.get<{ authorization_url: string }>(
        "/api/v1/auth/google/start",
      );
      window.location.assign(result.authorization_url);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Google sign-in is unavailable.",
      );
    }
  }

  return (
    <main className={styles.page}>
      <section className={styles.intro}>
        <Brand />
        <div>
          <div className={styles.kicker}>PERSONAL WORKSPACE</div>
          <h1>
            Life’s details,
            <br />
            beautifully organized.
          </h1>
          <p>
            One workspace for the records, responsibilities and next steps that
            matter.
          </p>
        </div>
        <div className={styles.introFoot}>
          LifeOS · Personal life intelligence
        </div>
      </section>
      <section className={styles.formSide}>
        <Link className={styles.back} to="/">
          <ArrowLeft size={16} /> Back to workspace
        </Link>
        <div className={styles.formCard}>
          <div className={styles.icon}>
            <LockKeyhole size={21} />
          </div>
          <div className={styles.kicker}>ACCOUNT ACCESS</div>
          <h2>{isLogin ? "Welcome back" : "Create your workspace"}</h2>
          <p>
            {isLogin
              ? "Sign in to your LifeOS account."
              : "Set up your personal LifeOS account."}
          </p>
          <form onSubmit={(event) => void handleSubmit(event)}>
            {!isLogin && (
              <label>
                Display name
                <input
                  value={displayName}
                  onChange={(e) => setDisplayName(e.target.value)}
                  autoComplete="name"
                  placeholder="Your name"
                  required
                />
              </label>
            )}
            <label>
              Email address
              <input
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                autoComplete="email"
                placeholder="you@example.com"
                required
              />
            </label>
            <label>
              Password
              <input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                autoComplete={isLogin ? "current-password" : "new-password"}
                placeholder={
                  isLogin ? "Enter your password" : "Minimum 10 characters"
                }
                minLength={isLogin ? 1 : 10}
                required
              />
            </label>
            <button type="submit" disabled={submitting}>
              {submitting
                ? "Please wait…"
                : isLogin
                  ? "Sign in"
                  : "Create account"}{" "}
              <ArrowRight size={16} />
            </button>
            <button
              type="button"
              onClick={() => void handleGoogle()}
              style={{
                background: "var(--surface)",
                color: "var(--ink)",
                border: "1px solid var(--line)",
              }}
            >
              Continue with Google
            </button>
          </form>
          {error && (
            <p className={styles.notice} role="alert">
              {error}
            </p>
          )}
          <p className={styles.switch}>
            {isLogin ? "New to LifeOS?" : "Already have an account?"}{" "}
            <Link
              to={isLogin ? "/register" : "/login"}
              onClick={() => setError(null)}
            >
              {isLogin ? "Register" : "Login"}
            </Link>
          </p>
        </div>
      </section>
    </main>
  );
}
