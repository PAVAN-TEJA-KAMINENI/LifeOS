import { useState } from "react";
import { Link } from "react-router-dom";
import { ArrowLeft, ArrowRight, LockKeyhole } from "lucide-react";
import { Brand } from "../components/Brand";
import styles from "./Auth.module.css";

export function AuthPage({ mode }: { mode: "login" | "register" }) {
  const [notice, setNotice] = useState(false);
  const login = mode === "login";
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
          <div className={styles.kicker}>ACCOUNT PREVIEW</div>
          <h2>{login ? "Welcome back" : "Create your workspace"}</h2>
          <p>
            {login
              ? "Sign in to your LifeOS account."
              : "Set up your personal LifeOS account."}
          </p>
          <form
            onSubmit={(event) => {
              event.preventDefault();
              setNotice(true);
            }}
          >
            {!login && (
              <label>
                Display name
                <input autoComplete="name" placeholder="Your name" required />
              </label>
            )}
            <label>
              Email address
              <input
                type="email"
                autoComplete="email"
                placeholder="you@example.com"
                required
              />
            </label>
            <label>
              Password
              <input
                type="password"
                autoComplete={login ? "current-password" : "new-password"}
                placeholder="Enter your password"
                required
              />
            </label>
            <button type="submit">
              {login ? "Continue to login" : "Continue to registration"}{" "}
              <ArrowRight size={16} />
            </button>
          </form>
          {notice && (
            <p className={styles.notice} role="status">
              Account access is a preview and is unavailable in M0.3.
            </p>
          )}
          <p className={styles.switch}>
            {login ? "New to LifeOS?" : "Already have an account?"}{" "}
            <Link
              to={login ? "/register" : "/login"}
              onClick={() => setNotice(false)}
            >
              {login ? "Register" : "Login"}
            </Link>
          </p>
        </div>
      </section>
    </main>
  );
}
