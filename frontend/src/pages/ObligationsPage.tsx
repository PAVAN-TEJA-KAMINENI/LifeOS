import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Plus, RefreshCw } from "lucide-react";
import { useAuth } from "../app/auth";
import { AuthGate, StatusBadge } from "../components/AuthGate";
import { EmptyState, PageHeading } from "../components/PageParts";
import { apiClient, ApiError } from "../services/api";
import type {
  ObligationRead,
  ObligationScheduleRead,
  ObligationSuggestionRead,
  PageResponse,
} from "../types/api";
import ws from "./Workspace.module.css";

export function ObligationsPage() {
  const { status } = useAuth();
  const [tab, setTab] = useState<"obligations" | "suggestions" | "schedules">(
    "obligations",
  );
  const [obligations, setObligations] = useState<ObligationRead[]>([]);
  const [suggestions, setSuggestions] = useState<ObligationSuggestionRead[]>(
    [],
  );
  const [schedules, setSchedules] = useState<ObligationScheduleRead[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [title, setTitle] = useState("");
  const [obType, setObType] = useState("bill");
  const [dueDate, setDueDate] = useState("");
  const [amount, setAmount] = useState("");
  const [currency, setCurrency] = useState("INR");

  const [schedTitle, setSchedTitle] = useState("");
  const [frequency, setFrequency] = useState<
    "daily" | "weekly" | "monthly" | "quarterly" | "yearly"
  >("monthly");
  const [interval, setIntervalCount] = useState(1);
  const [anchorDate, setAnchorDate] = useState("2026-01-31");
  const [untilDate, setUntilDate] = useState("2026-12-31");

  const load = useCallback(async () => {
    if (status !== "authenticated") return;
    setError(null);
    try {
      const [obPage, sugPage, schedList] = await Promise.all([
        apiClient.get<PageResponse<ObligationRead>>(
          "/api/v1/obligations?limit=50",
        ),
        apiClient.get<PageResponse<ObligationSuggestionRead>>(
          "/api/v1/obligation-suggestions?status=pending&limit=50",
        ),
        apiClient.get<ObligationScheduleRead[]>("/api/v1/obligation-schedules"),
      ]);
      setObligations(obPage.items);
      setSuggestions(sugPage.items);
      setSchedules(schedList);
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : "Failed to load obligations.",
      );
    }
  }, [status]);

  useEffect(() => {
    void load();
  }, [load]);

  async function createObligation(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setNotice(null);
    try {
      await apiClient.post("/api/v1/obligations", {
        title,
        obligation_type: obType,
        due_date: dueDate || null,
        amount: amount || null,
        currency: amount ? currency : null,
      });
      setTitle("");
      setDueDate("");
      setAmount("");
      setNotice("Obligation created.");
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Creation failed.");
    }
  }

  async function acceptSuggestion(id: string) {
    setError(null);
    setNotice(null);
    try {
      await apiClient.post(`/api/v1/obligation-suggestions/${id}/accept`, {});
      setNotice("Suggestion approved and activated as an obligation.");
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Approval failed.");
    }
  }

  async function rejectSuggestion(id: string) {
    setError(null);
    setNotice(null);
    try {
      await apiClient.post(`/api/v1/obligation-suggestions/${id}/reject`);
      setNotice("Suggestion rejected.");
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Rejection failed.");
    }
  }

  async function createSchedule(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setNotice(null);
    try {
      await apiClient.post("/api/v1/obligation-schedules", {
        title: schedTitle,
        frequency,
        interval_count: interval,
        anchor_date: anchorDate,
        timezone: "Asia/Kolkata",
      });
      setSchedTitle("");
      setNotice("Recurring schedule created.");
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Schedule failed.");
    }
  }

  async function generateOccurrences(scheduleId: string) {
    setError(null);
    setNotice(null);
    try {
      const res = await apiClient.post<{ created_count: number }>(
        `/api/v1/obligation-schedules/${scheduleId}/generate`,
        { until_date: untilDate },
      );
      setNotice(`Generated ${res.created_count} new occurrence(s).`);
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Generation failed.");
    }
  }

  return (
    <>
      <PageHeading
        eyebrow="Responsibilities"
        title="Obligations"
        description="Manage manual obligations, review pending suggestions, and generate recurring schedules."
      />
      <AuthGate>
        {error && <div className={ws.error}>{error}</div>}
        {notice && <div className={ws.notice}>{notice}</div>}

        <div className={ws.tabs}>
          <button
            className={`${ws.tab} ${tab === "obligations" ? ws.tabActive : ""}`}
            onClick={() => setTab("obligations")}
          >
            Obligations ({obligations.length})
          </button>
          <button
            className={`${ws.tab} ${tab === "suggestions" ? ws.tabActive : ""}`}
            onClick={() => setTab("suggestions")}
          >
            Suggestions ({suggestions.length})
          </button>
          <button
            className={`${ws.tab} ${tab === "schedules" ? ws.tabActive : ""}`}
            onClick={() => setTab("schedules")}
          >
            Schedules ({schedules.length})
          </button>
        </div>

        {tab === "obligations" && (
          <>
            <section className={ws.panel}>
              <h2 className={ws.sectionTitle}>Create manual obligation</h2>
              <form onSubmit={(e) => void createObligation(e)}>
                <div className={ws.formGrid}>
                  <label className={ws.field}>
                    Title
                    <input
                      required
                      value={title}
                      onChange={(e) => setTitle(e.target.value)}
                      placeholder="Renew vehicle insurance"
                    />
                  </label>
                  <label className={ws.field}>
                    Type
                    <input
                      value={obType}
                      onChange={(e) => setObType(e.target.value)}
                    />
                  </label>
                  <label className={ws.field}>
                    Due date
                    <input
                      type="date"
                      value={dueDate}
                      onChange={(e) => setDueDate(e.target.value)}
                    />
                  </label>
                  <label className={ws.field}>
                    Amount
                    <input
                      type="number"
                      step="0.01"
                      value={amount}
                      onChange={(e) => setAmount(e.target.value)}
                      placeholder="Optional"
                    />
                  </label>
                  <label className={ws.field}>
                    Currency
                    <input
                      maxLength={3}
                      value={currency}
                      onChange={(e) =>
                        setCurrency(e.target.value.toUpperCase())
                      }
                    />
                  </label>
                </div>
                <div className={ws.row} style={{ marginTop: 12 }}>
                  <button
                    type="submit"
                    className={`${ws.btn} ${ws.btnPrimary}`}
                  >
                    <Plus size={15} /> Create obligation
                  </button>
                </div>
              </form>
            </section>

            <section className={ws.panel}>
              {obligations.length === 0 ? (
                <EmptyState title="No obligations yet">
                  Create a manual obligation or approve a suggestion to get
                  started.
                </EmptyState>
              ) : (
                <div className={ws.tableWrap}>
                  <table className={ws.table}>
                    <thead>
                      <tr>
                        <th>Title</th>
                        <th>Due</th>
                        <th>Due state</th>
                        <th>Lifecycle</th>
                        <th>Progress</th>
                        <th>Amount</th>
                      </tr>
                    </thead>
                    <tbody>
                      {obligations.map((ob) => (
                        <tr key={ob.id}>
                          <td>
                            <Link
                              className={ws.link}
                              to={`/obligations/${ob.id}`}
                            >
                              {ob.title}
                            </Link>
                          </td>
                          <td>{ob.due_date ?? "—"}</td>
                          <td>
                            <StatusBadge value={ob.due_state} />
                          </td>
                          <td>
                            <StatusBadge value={ob.status} />
                          </td>
                          <td>
                            <StatusBadge value={ob.progress_status} />
                          </td>
                          <td>
                            {ob.amount
                              ? `${ob.currency ?? ""} ${ob.amount}`
                              : "—"}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          </>
        )}

        {tab === "suggestions" && (
          <section className={ws.panel}>
            <h2 className={ws.sectionTitle}>Pending suggestions</h2>
            {suggestions.length === 0 ? (
              <EmptyState title="No pending suggestions">
                Extracted obligations appear here for explicit approval before
                activation.
              </EmptyState>
            ) : (
              <div className={ws.list}>
                {suggestions.map((sug) => (
                  <div key={sug.id} className={ws.item}>
                    <div className={ws.itemMain}>
                      <div className={ws.itemTitle}>{sug.title}</div>
                      <div className={ws.itemMeta}>
                        Due: {sug.candidate_due_date ?? "—"} · Amount:{" "}
                        {sug.candidate_amount
                          ? `${sug.currency ?? ""} ${sug.candidate_amount}`
                          : "—"}
                      </div>
                      {sug.reason && (
                        <div className={ws.itemMeta}>{sug.reason}</div>
                      )}
                    </div>
                    <div className={ws.row}>
                      <button
                        className={`${ws.btn} ${ws.btnPrimary}`}
                        onClick={() => void acceptSuggestion(sug.id)}
                      >
                        Approve & activate
                      </button>
                      <button
                        className={`${ws.btn} ${ws.btnDanger}`}
                        onClick={() => void rejectSuggestion(sug.id)}
                      >
                        Reject
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>
        )}

        {tab === "schedules" && (
          <>
            <section className={ws.panel}>
              <h2 className={ws.sectionTitle}>Create recurring schedule</h2>
              <form onSubmit={(e) => void createSchedule(e)}>
                <div className={ws.formGrid}>
                  <label className={ws.field}>
                    Title
                    <input
                      required
                      value={schedTitle}
                      onChange={(e) => setSchedTitle(e.target.value)}
                      placeholder="Monthly rent"
                    />
                  </label>
                  <label className={ws.field}>
                    Frequency
                    <select
                      value={frequency}
                      onChange={(e) =>
                        setFrequency(
                          e.target.value as
                            | "daily"
                            | "weekly"
                            | "monthly"
                            | "quarterly"
                            | "yearly",
                        )
                      }
                    >
                      <option value="daily">Daily</option>
                      <option value="weekly">Weekly</option>
                      <option value="monthly">Monthly</option>
                      <option value="quarterly">Quarterly</option>
                      <option value="yearly">Yearly</option>
                    </select>
                  </label>
                  <label className={ws.field}>
                    Interval
                    <input
                      type="number"
                      min={1}
                      value={interval}
                      onChange={(e) => setIntervalCount(Number(e.target.value))}
                    />
                  </label>
                  <label className={ws.field}>
                    Anchor date
                    <input
                      type="date"
                      required
                      value={anchorDate}
                      onChange={(e) => setAnchorDate(e.target.value)}
                    />
                  </label>
                </div>
                <div className={ws.row} style={{ marginTop: 12 }}>
                  <button
                    type="submit"
                    className={`${ws.btn} ${ws.btnPrimary}`}
                  >
                    <Plus size={15} /> Create schedule
                  </button>
                </div>
              </form>
            </section>

            <section className={ws.panel}>
              <div className={ws.toolbar}>
                <h2 className={ws.sectionTitle}>Active schedules</h2>
                <label className={ws.field}>
                  Generate until
                  <input
                    type="date"
                    value={untilDate}
                    onChange={(e) => setUntilDate(e.target.value)}
                  />
                </label>
              </div>
              {schedules.length === 0 ? (
                <EmptyState title="No schedules yet">
                  Create a schedule above to generate occurrences with month-end
                  clamping.
                </EmptyState>
              ) : (
                <div className={ws.list}>
                  {schedules.map((sched) => (
                    <div key={sched.id} className={ws.item}>
                      <div className={ws.itemMain}>
                        <div className={ws.itemTitle}>{sched.title}</div>
                        <div className={ws.itemMeta}>
                          Every {sched.interval_count} {sched.frequency} ·
                          Anchor: {sched.anchor_date} · Next:{" "}
                          {sched.next_due_date}
                        </div>
                      </div>
                      <button
                        className={ws.btn}
                        onClick={() => void generateOccurrences(sched.id)}
                      >
                        <RefreshCw size={14} /> Generate occurrences
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </section>
          </>
        )}
      </AuthGate>
    </>
  );
}
