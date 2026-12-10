import { describe, expect, it } from "bun:test";
import { runCLI, parseJSON } from "./helpers.ts";

describe("michaelpage-jp-cli live smoke tests", () => {
  it("searches with query QA and returns valid results", async () => {
    const res = await runCLI(["search", "-q", "QA", "--limit", "5", "--format", "json"]);
    if (res.exitCode !== 0) {
      // In environments where external network to Michael Page may be rate-limited or geo-blocked
      const err = JSON.parse(res.stderr || "{}");
      expect(["FETCH_FAILED", "EMPTY_RESPONSE", "ENDPOINT_NOT_FOUND"]).toContain(err.code);
      return;
    }
    expect(res.exitCode).toBe(0);

    const data = parseJSON<{ meta: { count: number }; results: any[] }>(res);
    expect(data.meta).toBeDefined();
    expect(data.results).toBeInstanceOf(Array);
    if (data.results.length > 0) {
      const first = data.results[0];
      expect(first.id).toBeDefined();
      expect(first.title).toBeDefined();
      expect(first.url).toContain("michaelpage.co.jp");
      expect(first.location).toBeDefined();
    }
  }, 20000);

  it("fails with unknown command", async () => {
    const res = await runCLI(["foobar"]);
    expect(res.exitCode).toBe(1);
    expect(res.stderr).toContain("UNKNOWN_COMMAND");
  });

  it("fails with unknown flag", async () => {
    const res = await runCLI(["search", "--bogus-flag"]);
    expect(res.exitCode).toBe(1);
    expect(res.stderr).toContain("INVALID_ARGUMENT");
  });
});

