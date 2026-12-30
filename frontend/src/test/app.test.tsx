import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { renderApp } from "./render";

function jsonResponse(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function stubUnauthenticatedFetch() {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/health/live")) {
        return jsonResponse({ status: "live" });
      }
      if (url.endsWith("/api/v1/auth/me")) {
        return jsonResponse(
          {
            error: {
              code: "unauthenticated",
              message: "Auth required",
              details: null,
            },
          },
          401,
        );
      }
      return jsonResponse({ items: [], total: 0, offset: 0, limit: 25 });
    }),
  );
}

beforeEach(() => {
  stubUnauthenticatedFetch();
});

describe("workspace shell and connected pages", () => {
  it("renders the dashboard and health status", async () => {
    renderApp();
    expect(
      screen.getByRole("heading", { name: "Dashboard" }),
    ).toBeInTheDocument();
    expect(await screen.findByText("API connected")).toBeInTheDocument();
  });

  it("prompts sign-in on protected pages when unauthenticated", async () => {
    const user = userEvent.setup();
    renderApp();
    await user.click(screen.getByRole("link", { name: "Documents" }));
    expect(
      screen.getByRole("heading", { name: "Documents", level: 1 }),
    ).toBeInTheDocument();
    expect(
      await screen.findByText("Sign in to access your data"),
    ).toBeInTheDocument();
  });

  it("loads authenticated dashboard summary and documents list", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.endsWith("/health/live"))
          return jsonResponse({ status: "live" });
        if (url.endsWith("/api/v1/auth/me")) {
          return jsonResponse({
            id: "u1",
            email: "alice@example.com",
            display_name: "Alice",
            email_verified_at: null,
            is_active: true,
            created_at: "2026-01-01T00:00:00Z",
            updated_at: "2026-01-01T00:00:00Z",
            has_google_linked: false,
            google_oauth_enabled: false,
          });
        }
        if (url.endsWith("/api/v1/dashboard/summary")) {
          return jsonResponse({
            documents_total: 3,
            documents_needs_review: 1,
            pending_suggestions: 2,
            obligations_active: 4,
            obligations_due_soon: 1,
            obligations_overdue: 1,
            obligations_verified: 2,
            assets_total: 1,
            actions_open: 5,
            notifications_unread: 1,
          });
        }
        if (url.includes("/api/v1/dashboard/activity")) {
          return jsonResponse({ items: [], total: 0, offset: 0, limit: 5 });
        }
        if (url.includes("/api/v1/documents")) {
          return jsonResponse({
            items: [
              {
                id: "d1",
                title: "Electricity Bill",
                document_type: "bill",
                status: "needs_review",
                notes: null,
                created_at: "2026-01-01T00:00:00Z",
                updated_at: "2026-01-01T00:00:00Z",
                current_version: null,
                version_count: 1,
              },
            ],
            total: 1,
            offset: 0,
            limit: 20,
          });
        }
        return jsonResponse({ items: [], total: 0, offset: 0, limit: 25 });
      }),
    );

    const user = userEvent.setup();
    renderApp();
    expect(await screen.findByText("Welcome back, Alice.")).toBeInTheDocument();
    expect(
      await screen.findByText("1 overdue · 1 due soon"),
    ).toBeInTheDocument();
    expect(
      screen.getByText("No upcoming responsibilities yet."),
    ).toBeInTheDocument();
    await user.click(screen.getByRole("link", { name: "Documents" }));
    expect(await screen.findByText("Electricity Bill")).toBeInTheDocument();
  });

  it("handles null, empty, and populated upcoming responsibilities", async () => {
    const baseSummary = {
      documents_total: 1,
      documents_needs_review: 0,
      pending_suggestions: 0,
      obligations_active: 1,
      obligations_due_soon: 1,
      obligations_overdue: 0,
      obligations_verified: 0,
      assets_total: 0,
      actions_open: 1,
      notifications_unread: 0,
    };

    const makeAuthFetch = (summaryBody: Record<string, unknown>) =>
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.endsWith("/health/live"))
          return jsonResponse({ status: "live" });
        if (url.endsWith("/api/v1/auth/me")) {
          return jsonResponse({
            id: "u1",
            email: "alice@example.com",
            display_name: "Alice",
            email_verified_at: null,
            is_active: true,
            created_at: "2026-01-01T00:00:00Z",
            updated_at: "2026-01-01T00:00:00Z",
            has_google_linked: false,
            google_oauth_enabled: false,
          });
        }
        if (url.endsWith("/api/v1/dashboard/summary")) {
          return jsonResponse(summaryBody);
        }
        if (url.includes("/api/v1/dashboard/activity")) {
          return jsonResponse({ items: [], total: 0, offset: 0, limit: 5 });
        }
        return jsonResponse({ items: [], total: 0, offset: 0, limit: 25 });
      });

    // Null upcoming field
    vi.stubGlobal("fetch", makeAuthFetch({ ...baseSummary, upcoming: null }));
    const first = renderApp();
    expect(
      await screen.findByText("No upcoming responsibilities yet."),
    ).toBeInTheDocument();
    first.unmount();

    // Empty upcoming list
    vi.stubGlobal("fetch", makeAuthFetch({ ...baseSummary, upcoming: [] }));
    const second = renderApp();
    expect(
      await screen.findByText("No upcoming responsibilities yet."),
    ).toBeInTheDocument();
    second.unmount();

    // Populated upcoming list
    vi.stubGlobal(
      "fetch",
      makeAuthFetch({
        ...baseSummary,
        upcoming: [
          {
            id: "ob-1",
            title: "Electricity Bill",
            due_date: "2027-01-08",
            amount: "1005.00",
            currency: "INR",
          },
        ],
      }),
    );
    renderApp();
    const link = await screen.findByRole("link", {
      name: /Electricity Bill/i,
    });
    expect(link).toHaveAttribute("href", "/obligations/ob-1");
    expect(screen.getByText(/Due 2027-01-08/)).toBeInTheDocument();
    expect(screen.getByText(/INR 1005\.00/)).toBeInTheDocument();
  });

  it("searches pages and collapses navigation", async () => {
    const user = userEvent.setup();
    renderApp();
    await user.click(screen.getByRole("button", { name: /search workspace/i }));
    await user.type(
      screen.getByPlaceholderText("Search pages or records…"),
      "assets",
    );
    await user.click(screen.getByRole("button", { name: /assets/i }));
    expect(
      screen.getByRole("heading", { name: "Assets", level: 1 }),
    ).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Collapse sidebar" }));
    expect(
      screen.getByRole("button", { name: "Expand sidebar" }),
    ).toBeInTheDocument();
  });

  it("renders not found and returns to the dashboard", async () => {
    const user = userEvent.setup();
    renderApp("/missing");
    expect(
      screen.getByRole("heading", { name: "This page isn’t here" }),
    ).toBeInTheDocument();
    await user.click(screen.getByRole("link", { name: "Back to dashboard" }));
    expect(
      screen.getByRole("heading", { name: "Dashboard" }),
    ).toBeInTheDocument();
  });

  it("shows an unavailable API state", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("offline")));
    renderApp();
    await waitFor(() =>
      expect(screen.getByText("API unavailable")).toBeInTheDocument(),
    );
  });

  it("submits login credentials and shows backend errors", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.endsWith("/api/v1/auth/login")) {
          return jsonResponse(
            {
              error: {
                code: "invalid_credentials",
                message: "Email or password is incorrect.",
                details: null,
              },
            },
            401,
          );
        }
        return jsonResponse(
          {
            error: {
              code: "unauthenticated",
              message: "Auth required",
              details: null,
            },
          },
          401,
        );
      }),
    );

    const user = userEvent.setup();
    renderApp("/login");
    await user.type(screen.getByLabelText("Email address"), "demo@example.com");
    await user.type(screen.getByLabelText("Password"), "wrongpass");
    await user.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Email or password is incorrect.",
    );
  });
});
