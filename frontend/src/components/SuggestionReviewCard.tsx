import { Link } from "react-router-dom";
import type { ObligationSuggestionRead } from "../types/api";
import ws from "../pages/Workspace.module.css";

export function SuggestionReviewCard({
  suggestion,
  onReview,
}: {
  suggestion: ObligationSuggestionRead;
  onReview: (id: string, decision: "accept" | "reject") => void;
}) {
  return (
    <div className={ws.item}>
      <div className={ws.itemMain}>
        <div className={ws.itemTitle}>{suggestion.title}</div>
        <div className={ws.itemMeta}>
          Due {suggestion.candidate_due_date ?? "not specified"} ·{" "}
          {suggestion.currency} {suggestion.candidate_amount ?? "—"}
        </div>
      </div>
      <span className={ws.itemMeta}>{suggestion.status}</span>
      {suggestion.status === "pending" ? (
        <div className={ws.row}>
          <button
            className={ws.btn}
            onClick={() => onReview(suggestion.id, "accept")}
          >
            Approve
          </button>
          <button
            className={ws.btn}
            onClick={() => onReview(suggestion.id, "reject")}
          >
            Reject
          </button>
        </div>
      ) : suggestion.resolved_obligation_id ? (
        <Link
          className={ws.link}
          to={`/obligations/${suggestion.resolved_obligation_id}`}
        >
          View responsibility
        </Link>
      ) : null}
    </div>
  );
}
