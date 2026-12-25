import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { getDashboard, getHealth } from "./api";
import { useApiReconnect } from "./useApiReconnect";

function jsonResponse(body: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
  } as Response;
}

describe("useApiReconnect", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("runs the callback when the API switches from snapshot to live data", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
    await getDashboard();

    const onReconnect = vi.fn();
    renderHook(() => useApiReconnect(onReconnect));

    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(jsonResponse({ status: "ok" })));
    await act(async () => {
      await getHealth();
    });
    expect(onReconnect).toHaveBeenCalledTimes(1);

    await act(async () => {
      await getHealth();
    });
    expect(onReconnect).toHaveBeenCalledTimes(1);
  });
});
