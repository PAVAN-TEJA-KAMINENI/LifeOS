import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../app/auth";
import { AuthGate, StatusBadge } from "../components/AuthGate";
import { EmptyState, PageHeading } from "../components/PageParts";
import { apiClient, ApiError } from "../services/api";
import type { ActionRead } from "../types/api";
import ws from "./Workspace.module.css";

export function ActionsPage() {
  const { status } = useAuth();
  const [actions, setActions] = useState<ActionRead[]>([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (status !== "authenticated") return;
    setError(null);
    const params = new URLSearchParams();
    if (statusFilter) params.set("status", statusFilter);
    try {
      const list = await apiClient.get<ActionRead[]>(
        `/api/v1/actions?${params.toString()}`,
      );
      setActions(list);
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : "Failed to load actions.",
      );
    }
  }, [status, statusFilter]);

  useEffect(() => {
    void load();
  }, [load]);

  async function act(actionId: string, verb: "complete" | "skip") {
    setError(null);
    try {
      await apiClient.post(`/api/v1/actions/${actionId}/${verb}`);
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Action update failed.");
    }
  }

  return (
    <>
      <PageHeading
        eyebrow="Next steps"
        title="Actions"
        description="Track ordered steps across all obligations."
      />
      <AuthGate>
        {error && <div className={ws.error}>{error}</div>}
        <section className={ws.panel}>
          <div className={ws.toolbar}>
            <div className={ws.tabs} style={{ marginBottom: 0 }}>
              {["", "todo", "in_progress", "completed", "skipped"].map((st) => (
                <button
                  key={st || "all"}
                  className={`${ws.tab} ${statusFilter === st ? ws.tabActive : ""}`}
                  onClick={() => setStatusFilter(st)}
                >
                  {st ? st.replaceAll("_", " ") : "All"}
                </button>
              ))}
            </div>
          </div>

          {actions.length === 0 ? (
            <EmptyState title="No actions found">
              Add actions inside any obligation detail page to build your
              checklist.
            </EmptyState>
          ) : (
            <div className={ws.list}>
              {actions.map((action) => (
                <div key={action.id} className={ws.item}>
                  <div className={ws.itemMain}>
                    <div className={ws.itemTitle}>{action.title}</div>
                    <div className={ws.itemMeta}>
                      Due: {action.due_date ?? "—"} ·{" "}
                      <Link
                        className={ws.link}
                        to={`/obligations/${action.obligation_id}`}
                      >
                        View obligation
                      </Link>
                    </div>
                  </div>
                  <StatusBadge value={action.status} />
                  <div className={ws.row}>
                    <button
                      className={ws.btn}
                      disabled={action.status === "completed"}
                      onClick={() => void act(action.id, "complete")}
                    >
                      Complete
                    </button>
                    <button
                      className={ws.btn}
                      disabled={action.status === "skipped"}
                      onClick={() => void act(action.id, "skip")}
                    >
                      Skip
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>
      </AuthGate>
    </>
  );
}
