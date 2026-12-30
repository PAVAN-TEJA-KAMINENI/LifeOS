import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, Plus } from "lucide-react";
import { useAuth } from "../app/auth";
import { AuthGate, StatusBadge } from "../components/AuthGate";
import { EmptyState, PageHeading } from "../components/PageParts";
import { apiClient, ApiError } from "../services/api";
import type {
  ActionRead,
  EvidenceRead,
  ObligationRead,
  ReminderRead,
  VerificationRead,
} from "../types/api";
import ws from "./Workspace.module.css";

export function ObligationDetailPage() {
  const { obligationId } = useParams<{ obligationId: string }>();
  const navigate = useNavigate();
  const { status } = useAuth();
  const [ob, setOb] = useState<ObligationRead | null>(null);
  const [actions, setActions] = useState<ActionRead[]>([]);
  const [evidence, setEvidence] = useState<EvidenceRead[]>([]);
  const [verifications, setVerifications] = useState<VerificationRead[]>([]);
  const [reminders, setReminders] = useState<ReminderRead[]>([]);
  const [dueDate, setDueDate] = useState("");
  const [actionTitle, setActionTitle] = useState("");
  const [evidenceNote, setEvidenceNote] = useState("");
  const [verifyStatus, setVerifyStatus] = useState<
    "approved" | "rejected" | "needs_more_info"
  >("approved");
  const [verifyNote, setVerifyNote] = useState("");
  const [reminderAt, setReminderAt] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (status !== "authenticated" || !obligationId) return;
    setError(null);
    try {
      const [detail, acts, evs, vers, rems] = await Promise.all([
        apiClient.get<ObligationRead>(`/api/v1/obligations/${obligationId}`),
        apiClient.get<ActionRead[]>(
          `/api/v1/obligations/${obligationId}/actions`,
        ),
        apiClient.get<EvidenceRead[]>(
          `/api/v1/obligations/${obligationId}/evidence`,
        ),
        apiClient.get<VerificationRead[]>(
          `/api/v1/obligations/${obligationId}/verifications`,
        ),
        apiClient.get<ReminderRead[]>(
          `/api/v1/reminders?obligation_id=${obligationId}`,
        ),
      ]);
      setOb(detail);
      setDueDate(detail.due_date ?? "");
      setActions(acts);
      setEvidence(evs);
      setVerifications(vers);
      setReminders(rems);
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : "Failed to load obligation.",
      );
    }
  }, [obligationId, status]);

  useEffect(() => {
    void load();
  }, [load]);

  async function saveDueDate() {
    if (!obligationId) return;
    setError(null);
    setNotice(null);
    try {
      const updated = await apiClient.patch<ObligationRead>(
        `/api/v1/obligations/${obligationId}`,
        { due_date: dueDate || null },
      );
      setOb(updated);
      setNotice("Due date updated (occurrence identity preserved).");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Update failed.");
    }
  }

  async function cancelObligation() {
    if (!obligationId) return;
    setError(null);
    try {
      await apiClient.post(`/api/v1/obligations/${obligationId}/cancel`);
      setNotice("Obligation cancelled.");
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Cancel failed.");
    }
  }

  async function supersedeObligation() {
    if (!obligationId) return;
    setError(null);
    try {
      const successor = await apiClient.post<ObligationRead>(
        `/api/v1/obligations/${obligationId}/supersede`,
        { due_date: dueDate || null },
      );
      navigate(`/obligations/${successor.id}`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Supersede failed.");
    }
  }

  async function addAction(e: React.FormEvent) {
    e.preventDefault();
    if (!obligationId) return;
    setError(null);
    try {
      await apiClient.post(`/api/v1/obligations/${obligationId}/actions`, {
        title: actionTitle,
      });
      setActionTitle("");
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to add action.");
    }
  }

  async function updateActionStatus(
    actionId: string,
    verb: "complete" | "skip",
  ) {
    setError(null);
    try {
      await apiClient.post(`/api/v1/actions/${actionId}/${verb}`);
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Action update failed.");
    }
  }

  async function addEvidence(e: React.FormEvent) {
    e.preventDefault();
    if (!obligationId) return;
    setError(null);
    try {
      await apiClient.post(`/api/v1/obligations/${obligationId}/evidence`, {
        evidence_type: "text",
        note: evidenceNote,
      });
      setEvidenceNote("");
      setNotice("Evidence added.");
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Evidence failed.");
    }
  }

  async function addVerification(e: React.FormEvent) {
    e.preventDefault();
    if (!obligationId) return;
    setError(null);
    try {
      await apiClient.post(`/api/v1/obligations/${obligationId}/verify`, {
        status: verifyStatus,
        note: verifyNote.trim() || null,
      });
      setVerifyNote("");
      setNotice("Verification decision recorded.");
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Verification failed.");
    }
  }

  async function addReminder(e: React.FormEvent) {
    e.preventDefault();
    if (!obligationId || !reminderAt) return;
    setError(null);
    try {
      await apiClient.post(`/api/v1/obligations/${obligationId}/reminders`, {
        scheduled_at: new Date(reminderAt).toISOString(),
        channel: "in_app",
      });
      setReminderAt("");
      setNotice("In-app reminder scheduled.");
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Reminder failed.");
    }
  }

  return (
    <>
      <Link className={ws.backLink} to="/obligations">
        <ArrowLeft size={15} /> Back to obligations
      </Link>
      <PageHeading
        eyebrow="Obligation detail"
        title={ob?.title ?? "Obligation"}
        description={
          ob
            ? `Type: ${ob.obligation_type} · Source: ${ob.source_type}${ob.occurrence_date ? ` · Occurrence: ${ob.occurrence_date}` : ""}`
            : "Manage lifecycle, actions, reminders, evidence, and verification."
        }
      >
        {ob && (
          <div className={ws.row}>
            <StatusBadge value={ob.status} />
            <StatusBadge value={ob.progress_status} />
            <StatusBadge value={ob.due_state} />
          </div>
        )}
      </PageHeading>
      <AuthGate>
        {error && <div className={ws.error}>{error}</div>}
        {notice && <div className={ws.notice}>{notice}</div>}
        {ob && (
          <>
            <section className={ws.panel}>
              <h2 className={ws.sectionTitle}>Lifecycle & due date</h2>
              <div className={ws.row}>
                <label className={ws.field}>
                  Due date
                  <input
                    type="date"
                    value={dueDate}
                    onChange={(e) => setDueDate(e.target.value)}
                  />
                </label>
                <button
                  className={`${ws.btn} ${ws.btnPrimary}`}
                  onClick={() => void saveDueDate()}
                  disabled={ob.status === "superseded"}
                  style={{ alignSelf: "flex-end" }}
                >
                  Update due date
                </button>
                <button
                  className={ws.btn}
                  onClick={() => void supersedeObligation()}
                  disabled={ob.status === "superseded"}
                  style={{ alignSelf: "flex-end" }}
                >
                  Supersede
                </button>
                <button
                  className={`${ws.btn} ${ws.btnDanger}`}
                  onClick={() => void cancelObligation()}
                  disabled={
                    ob.status === "cancelled" || ob.status === "superseded"
                  }
                  style={{ alignSelf: "flex-end" }}
                >
                  Cancel
                </button>
              </div>
            </section>

            <section className={ws.panel}>
              <h2 className={ws.sectionTitle}>Actions checklist</h2>
              <form
                className={ws.row}
                onSubmit={(e) => void addAction(e)}
                style={{ marginBottom: 14 }}
              >
                <input
                  required
                  value={actionTitle}
                  onChange={(e) => setActionTitle(e.target.value)}
                  placeholder="Add next step…"
                  style={{
                    flex: 1,
                    padding: "8px 12px",
                    borderRadius: 10,
                    border: "1px solid var(--line)",
                  }}
                />
                <button className={ws.btn} type="submit">
                  <Plus size={14} /> Add action
                </button>
              </form>
              {actions.length === 0 ? (
                <EmptyState title="No actions yet">
                  Add ordered actions to guide completion.
                </EmptyState>
              ) : (
                <div className={ws.list}>
                  {actions.map((a) => (
                    <div key={a.id} className={ws.item}>
                      <div className={ws.itemMain}>
                        <div className={ws.itemTitle}>
                          {a.position + 1}. {a.title}
                        </div>
                        <div className={ws.itemMeta}>
                          {a.depends_on_ids.length > 0
                            ? `Depends on ${a.depends_on_ids.length} action(s)`
                            : "No prerequisites"}
                        </div>
                      </div>
                      <StatusBadge value={a.status} />
                      <div className={ws.row}>
                        <button
                          className={ws.btn}
                          disabled={a.status === "completed"}
                          onClick={() =>
                            void updateActionStatus(a.id, "complete")
                          }
                        >
                          Complete
                        </button>
                        <button
                          className={ws.btn}
                          disabled={a.status === "skipped"}
                          onClick={() => void updateActionStatus(a.id, "skip")}
                        >
                          Skip
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </section>

            <div className={ws.grid2}>
              <section className={ws.panel}>
                <h2 className={ws.sectionTitle}>Evidence</h2>
                <form
                  onSubmit={(e) => void addEvidence(e)}
                  style={{ marginBottom: 14 }}
                >
                  <label className={ws.field}>
                    Text evidence note
                    <input
                      required
                      value={evidenceNote}
                      onChange={(e) => setEvidenceNote(e.target.value)}
                      placeholder="Confirmation or receipt reference"
                    />
                  </label>
                  <button
                    className={ws.btn}
                    type="submit"
                    style={{ marginTop: 8 }}
                  >
                    Add evidence
                  </button>
                </form>
                <div className={ws.list}>
                  {evidence.map((ev) => (
                    <div key={ev.id} className={ws.item}>
                      <div className={ws.itemMain}>
                        <div className={ws.itemTitle}>{ev.evidence_type}</div>
                        <div className={ws.itemMeta}>
                          {ev.note ?? ev.document_file_id ?? ev.storage_key}
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              </section>

              <section className={ws.panel}>
                <h2 className={ws.sectionTitle}>Verification history</h2>
                <form
                  onSubmit={(e) => void addVerification(e)}
                  style={{ marginBottom: 14 }}
                >
                  <div className={ws.row}>
                    <label className={ws.field}>
                      Decision
                      <select
                        value={verifyStatus}
                        onChange={(e) =>
                          setVerifyStatus(
                            e.target.value as
                              "approved" | "rejected" | "needs_more_info",
                          )
                        }
                      >
                        <option value="approved">Approved</option>
                        <option value="needs_more_info">Needs more info</option>
                        <option value="rejected">Rejected</option>
                      </select>
                    </label>
                    <label className={ws.field} style={{ flex: 1 }}>
                      Note
                      <input
                        value={verifyNote}
                        onChange={(e) => setVerifyNote(e.target.value)}
                        placeholder="Optional verification note"
                      />
                    </label>
                  </div>
                  <button
                    className={`${ws.btn} ${ws.btnPrimary}`}
                    type="submit"
                    style={{ marginTop: 8 }}
                  >
                    Record verification
                  </button>
                </form>
                <div className={ws.list}>
                  {verifications.map((ver) => (
                    <div key={ver.id} className={ws.item}>
                      <div className={ws.itemMain}>
                        <div className={ws.itemMeta}>
                          {new Date(ver.verified_at).toLocaleString()}
                        </div>
                        {ver.note && <div>{ver.note}</div>}
                      </div>
                      <StatusBadge value={ver.status} />
                    </div>
                  ))}
                </div>
              </section>
            </div>

            <section className={ws.panel}>
              <h2 className={ws.sectionTitle}>In-app reminders</h2>
              <form
                className={ws.row}
                onSubmit={(e) => void addReminder(e)}
                style={{ marginBottom: 14 }}
              >
                <label className={ws.field}>
                  Schedule time
                  <input
                    type="datetime-local"
                    required
                    value={reminderAt}
                    onChange={(e) => setReminderAt(e.target.value)}
                  />
                </label>
                <button
                  className={ws.btn}
                  type="submit"
                  style={{ alignSelf: "flex-end" }}
                >
                  Schedule reminder
                </button>
              </form>
              <div className={ws.list}>
                {reminders.map((rem) => (
                  <div key={rem.id} className={ws.item}>
                    <div className={ws.itemMain}>
                      <div className={ws.itemTitle}>
                        {new Date(rem.scheduled_at).toLocaleString()}
                      </div>
                      <div className={ws.itemMeta}>{rem.channel}</div>
                    </div>
                    <StatusBadge value={rem.status} />
                  </div>
                ))}
              </div>
            </section>
          </>
        )}
      </AuthGate>
    </>
  );
}
