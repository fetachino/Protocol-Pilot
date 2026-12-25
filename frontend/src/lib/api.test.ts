import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import {
  ApiError,
  askQuestion,
  getApiSource,
  getDashboard,
  getHealth,
  getProtocol,
  retryDelayMs,
  subscribeApiReconnect,
  uploadProtocol,
} from "./api";

function jsonResponse(body: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
  } as Response;
}

describe("api client fallback and errors", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("falls back to the bundled snapshot for reads when the API is unreachable", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
    const dashboard = await getDashboard();
    expect(dashboard.stats.protocols).toBeGreaterThanOrEqual(4);
    expect(dashboard.agents).toHaveLength(6);
    expect(getApiSource()).toBe("snapshot");

    const protocol = await getProtocol(1);
    expect(protocol.protocol_number).toBe("HT-301");
    expect(protocol.latest_agent_run?.messages.length).toBeGreaterThan(0);
  });

  it("does not fall back for writes and explains that nothing was saved", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
    const file = new File(["%PDF-1.4"], "sample.pdf", { type: "application/pdf" });
    await expect(uploadProtocol(file)).rejects.toMatchObject({
      name: "ApiError",
      status: 0,
      message: expect.stringContaining("this change was not saved"),
    });
    await expect(askQuestion(1, "What is the HbA1c range?")).rejects.toBeInstanceOf(ApiError);
  });

  it("uses the snapshot when a waking server returns a gateway error", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(jsonResponse({ detail: "Bad gateway" }, 503)));
    const dashboard = await getDashboard();
    expect(dashboard.stats.protocols).toBeGreaterThanOrEqual(4);
    expect(getApiSource()).toBe("snapshot");
  });

  it("tells listeners when the live API comes back after snapshot mode", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
    await getDashboard();
    expect(getApiSource()).toBe("snapshot");

    const onReconnect = vi.fn();
    const unsubscribe = subscribeApiReconnect(onReconnect);
    try {
      vi.stubGlobal("fetch", vi.fn().mockResolvedValue(jsonResponse({ status: "ok" })));
      await getHealth();
      expect(getApiSource()).toBe("live");
      expect(onReconnect).toHaveBeenCalledTimes(1);

      await getHealth();
      expect(onReconnect).toHaveBeenCalledTimes(1);
    } finally {
      unsubscribe();
    }
  });

  it("backs off gently while retrying a sleeping API", () => {
    expect(retryDelayMs(0)).toBe(2000);
    expect(retryDelayMs(1)).toBe(5000);
    expect(retryDelayMs(2)).toBe(10000);
    expect(retryDelayMs(3)).toBe(20000);
    expect(retryDelayMs(4)).toBe(30000);
    expect(retryDelayMs(50)).toBe(30000);
  });

  it("uses live data and marks the source as live", async () => {
    const health = {
      status: "ok",
      app: "ProtocolPilot API",
      version: "1.0.0",
      database: "sqlite",
      queue: "inline",
      llm_provider: "offline",
      vector_store: "sqlite-cosine",
    };
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(health));
    vi.stubGlobal("fetch", fetchMock);
    const result = await getHealth();
    expect(result).toEqual(health);
    expect(getApiSource()).toBe("live");
    expect(fetchMock).toHaveBeenCalledWith("http://localhost:8000/health", expect.objectContaining({ method: "GET" }));
  });

  it("shows the API detail message for a client error and does not fall back", async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ detail: "Protocol 999999 was not found." }, 404));
    vi.stubGlobal("fetch", fetchMock);
    await expect(getProtocol(999999)).rejects.toMatchObject({
      status: 404,
      message: "Protocol 999999 was not found.",
    });
  });

  it("waits long enough for a sleeping free API to wake up", async () => {
    vi.useFakeTimers();
    try {
      let capturedSignal: AbortSignal | undefined;
      const fetchMock = vi.fn((_url: string, init?: RequestInit) => {
        capturedSignal = init?.signal ?? undefined;
        return new Promise<Response>((resolve) => {
          init?.signal?.addEventListener("abort", () => resolve(jsonResponse({}, 499)));
          window.setTimeout(
            () =>
              resolve(
                jsonResponse({
                  status: "ok",
                  app: "ProtocolPilot API",
                  version: "1.0.0",
                  database: "postgresql",
                  queue: "redis",
                  llm_provider: "offline",
                  vector_store: "pgvector",
                }),
              ),
            55000,
          );
        });
      });
      vi.stubGlobal("fetch", fetchMock);
      const pending = getHealth();
      await vi.advanceTimersByTimeAsync(16000);
      expect(capturedSignal?.aborted).toBe(false);
      await vi.advanceTimersByTimeAsync(40000);
      const health = await pending;
      expect(health.status).toBe("ok");
    } finally {
      vi.useRealTimers();
    }
  });

  it("joins validation error messages", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValue(jsonResponse({ detail: [{ msg: "Field required" }, { msg: "Too short" }] }, 422));
    vi.stubGlobal("fetch", fetchMock);
    await expect(askQuestion(1, "a")).rejects.toMatchObject({
      status: 422,
      message: "Field required Too short",
    });
  });
});
