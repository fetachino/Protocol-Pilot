import { describe, expect, it } from "vitest";

import { formatDate, formatMs, formatPercent, formatUsd, pluralize, titleCase, truncate } from "./format";

describe("format helpers", () => {
  it("formats percentages and missing values", () => {
    expect(formatPercent(1)).toBe("100%");
    expect(formatPercent(0.9244, 1)).toBe("92.4%");
    expect(formatPercent(undefined)).toBe("n/a");
  });

  it("formats money and latency", () => {
    expect(formatUsd(0)).toBe("$0.0000");
    expect(formatUsd(0.0123, 4)).toBe("$0.0123");
    expect(formatMs(61)).toBe("61.0 ms");
    expect(formatMs(1250)).toBe("1.25 s");
    expect(formatMs(null)).toBe("n/a");
  });

  it("formats text and dates", () => {
    expect(titleCase("needs_review")).toBe("Needs Review");
    expect(truncate("abcdefghij", 6)).toBe("abcde…");
    expect(truncate("short", 10)).toBe("short");
    expect(pluralize(1, "review")).toBe("review");
    expect(pluralize(2, "review")).toBe("reviews");
    expect(formatDate(null)).toBe("n/a");
    expect(formatDate("2026-01-02T03:04:05Z")).not.toBe("n/a");
    expect(formatDate("not-a-date")).toBe("not-a-date");
  });
});
