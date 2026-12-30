import { describe, expect, it, vi } from "vitest";
import { ApiError, createApiClient } from "../services/api";
import { getLiveness } from "../services/health";

describe("API client", () => {
  it("returns JSON on success", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValue(
        new Response(JSON.stringify({ value: 1 }), { status: 200 }),
      );
    vi.stubGlobal("fetch", fetchMock);
    await expect(
      createApiClient("http://localhost:8000/").get("/example"),
    ).resolves.toEqual({ value: 1 });
    expect(fetchMock).toHaveBeenCalledWith(
      "http://localhost:8000/example",
      expect.objectContaining({ method: "GET", credentials: "include" }),
    );
  });

  it("preserves the API error contract", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({
            error: { code: "not_ready", message: "Not ready", details: {} },
          }),
          { status: 503 },
        ),
      ),
    );
    await expect(
      createApiClient("").get("/health/ready"),
    ).rejects.toMatchObject({
      name: "ApiError",
      status: 503,
      code: "not_ready",
      message: "Not ready",
    });
  });

  it("reports a useful error for non-JSON proxy failures", async () => {
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValue(
          new Response("Upstream unavailable", { status: 502 }),
        ),
    );
    await expect(createApiClient("").get("/health/live")).rejects.toMatchObject(
      {
        name: "ApiError",
        status: 502,
        code: "http_error",
        message: "Request failed (502).",
      },
    );
  });

  it("reports network failures", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("offline")));
    await expect(createApiClient("").get("/example")).rejects.toBeInstanceOf(
      ApiError,
    );
  });

  it("checks backend liveness", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValue(
        new Response(JSON.stringify({ status: "live" }), { status: 200 }),
      );
    vi.stubGlobal("fetch", fetchMock);
    await expect(getLiveness()).resolves.toEqual({ status: "live" });
    expect(fetchMock).toHaveBeenCalledWith("/health/live", expect.any(Object));
  });

  it("forwards CSRF cookie header on state-changing requests", async () => {
    document.cookie = "lifeos_csrf=abc123; path=/";
    const fetchMock = vi
      .fn()
      .mockResolvedValue(
        new Response(JSON.stringify({ ok: true }), { status: 200 }),
      );
    vi.stubGlobal("fetch", fetchMock);
    await createApiClient("").post("/api/v1/assets", { name: "Car" });
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/v1/assets",
      expect.objectContaining({
        method: "POST",
        credentials: "include",
        headers: expect.objectContaining({
          "Content-Type": "application/json",
          "X-CSRF-Token": "abc123",
        }),
      }),
    );
  });
});
