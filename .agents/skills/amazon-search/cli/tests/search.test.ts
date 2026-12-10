import { describe, test, expect } from "bun:test";
import { buildSearchUrl, parseAmazonDate, extractAmazonJobId } from "../src/helpers.ts";

describe("amazon-search helpers", () => {
  test("buildSearchUrl handles query, country code, and limit", () => {
    const url = buildSearchUrl({ query: "SDET", location: "India", limit: 25 });
    expect(url).toContain("base_query=SDET");
    expect(url).toContain("country=IND");
    expect(url).toContain("result_limit=25");
    expect(url).toContain("sort=recent");
  });

  test("buildSearchUrl handles remote/virtual location", () => {
    const url = buildSearchUrl({ query: "QA", location: "Remote", limit: 15 });
    expect(url).toContain("base_query=QA");
    expect(url).toContain("is_virtual=1");
  });

  test("parseAmazonDate converts human date to ISO", () => {
    expect(parseAmazonDate("November 21, 2026")).toBe("2026-11-21");
    expect(parseAmazonDate("March 12, 2026")).toBe("2026-03-12");
    expect(parseAmazonDate("")).toBeNull();
  });

  test("extractAmazonJobId extracts numeric ID from URL or bare ID", () => {
    expect(extractAmazonJobId("10607561")).toBe("10607561");
    expect(
      extractAmazonJobId(
        "https://www.amazon.jobs/en/jobs/10607561/quality-assurance-engineer-prime-video-sports"
      )
    ).toBe("10607561");
  });
});
