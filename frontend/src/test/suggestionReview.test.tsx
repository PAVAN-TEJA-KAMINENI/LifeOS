import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { SuggestionReviewCard } from "../components/SuggestionReviewCard";
import type { ObligationSuggestionRead } from "../types/api";

const suggestion: ObligationSuggestionRead = {
  id: "suggestion",
  document_id: "document",
  extraction_run_id: "run",
  title: "Electricity bill",
  obligation_type: "electricity_bill",
  candidate_due_date: "2027-01-08",
  candidate_amount: "1005.00",
  currency: "INR",
  confidence: null,
  reason: null,
  source_reference: null,
  status: "pending",
  resolved_obligation_id: null,
  reviewed_at: null,
  created_at: "2026-12-30",
  updated_at: "2026-12-30",
};

describe("suggestion review", () => {
  it("shows the proposed payment and sends explicit review decisions", () => {
    const review = vi.fn();
    render(
      <MemoryRouter>
        <SuggestionReviewCard suggestion={suggestion} onReview={review} />
      </MemoryRouter>,
    );
    expect(screen.getByText(/2027-01-08/)).toBeInTheDocument();
    expect(screen.getByText(/INR 1005.00/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Approve" }));
    expect(review).toHaveBeenCalledWith("suggestion", "accept");
    fireEvent.click(screen.getByRole("button", { name: "Reject" }));
    expect(review).toHaveBeenCalledWith("suggestion", "reject");
  });

  it("links an approved responsibility without offering another approval", () => {
    render(
      <MemoryRouter>
        <SuggestionReviewCard
          suggestion={{
            ...suggestion,
            status: "accepted",
            resolved_obligation_id: "obligation",
          }}
          onReview={vi.fn()}
        />
      </MemoryRouter>,
    );
    expect(
      screen.getByRole("link", { name: "View responsibility" }),
    ).toHaveAttribute("href", "/obligations/obligation");
    expect(
      screen.queryByRole("button", { name: "Approve" }),
    ).not.toBeInTheDocument();
  });
});
