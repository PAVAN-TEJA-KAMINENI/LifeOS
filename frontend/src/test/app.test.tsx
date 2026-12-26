import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { renderApp } from "./render";

beforeEach(() => {
  vi.stubGlobal(
    "fetch",
    vi
      .fn()
      .mockResolvedValue(
        new Response(JSON.stringify({ status: "live" }), { status: 200 }),
      ),
  );
});

describe("workspace shell", () => {
  it("renders the dashboard and health status", async () => {
    renderApp();
    expect(
      screen.getByRole("heading", { name: "Dashboard" }),
    ).toBeInTheDocument();
    expect(await screen.findByText("API connected")).toBeInTheDocument();
  });

  it("navigates and filters demo records", async () => {
    const user = userEvent.setup();
    renderApp();
    await user.click(screen.getByRole("link", { name: "Documents" }));
    expect(
      screen.getByRole("heading", { name: "Documents", level: 1 }),
    ).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Insurance" }));
    expect(screen.getByText("Vehicle insurance policy")).toBeInTheDocument();
    expect(screen.queryByText("Apartment lease")).not.toBeInTheDocument();
  });

  it("searches pages and collapses navigation", async () => {
    const user = userEvent.setup();
    renderApp();
    await user.click(screen.getByRole("button", { name: /search workspace/i }));
    await user.type(
      screen.getByPlaceholderText("Find a workspace page…"),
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

  it("labels account forms as previews", async () => {
    const user = userEvent.setup();
    renderApp("/login");
    await user.type(screen.getByLabelText("Email address"), "demo@example.com");
    await user.type(screen.getByLabelText("Password"), "example");
    await user.click(screen.getByRole("button", { name: "Continue to login" }));
    expect(screen.getByRole("status")).toHaveTextContent("unavailable in M0.3");
  });
});
