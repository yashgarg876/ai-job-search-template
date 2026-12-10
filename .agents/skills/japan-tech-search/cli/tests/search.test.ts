import { describe, expect, it } from "bun:test";
import {
  TARGET_COMPANIES,
  stripHtml,
  parseDate,
  fetchPayPayJobs,
  fetchWorkableJobs,
  fetchRakutenJobs
} from "../src/helpers.ts";

describe("japan-tech-search helpers", () => {
  it("includes all 5 target Japanese companies", () => {
    expect(TARGET_COMPANIES).toContain("paypay");
    expect(TARGET_COMPANIES).toContain("mercari");
    expect(TARGET_COMPANIES).toContain("smartnews");
    expect(TARGET_COMPANIES).toContain("caddi");
    expect(TARGET_COMPANIES).toContain("rakuten");
    expect(TARGET_COMPANIES.length).toBe(5);
  });

  it("strips HTML tags and decodes entities properly", () => {
    const html = "<p>Join <strong>PayPay &amp; Merpay</strong> in Tokyo! <script>alert(1)</script></p>";
    const cleaned = stripHtml(html);
    expect(cleaned).toBe("Join PayPay & Merpay in Tokyo!");
  });

  it("parses valid dates and rejects invalid dates", () => {
    expect(parseDate("2026-10-17T12:00:00Z")).toBe("2026-10-17");
    expect(parseDate(null)).toBeNull();
    expect(parseDate("invalid-date")).toBeNull();
  });

  it("fetches PayPay jobs from Greenhouse API or handles network safely", async () => {
    const jobs = await fetchPayPayJobs();
    expect(Array.isArray(jobs)).toBe(true);
    if (jobs.length > 0) {
      const first = jobs[0];
      expect(first.company).toBe("PayPay");
      expect(first.url).toContain("paypay");
      expect(first.id).toStartWith("paypay/");
    }
  });

  it("fetches Mercari jobs from Workable API or handles network safely", async () => {
    const jobs = await fetchWorkableJobs("mercari", "Mercari");
    expect(Array.isArray(jobs)).toBe(true);
    if (jobs.length > 0) {
      const first = jobs[0];
      expect(first.company).toBe("Mercari");
      expect(first.url).toContain("workable.com/mercari");
    }
  });

  it("fetches Rakuten jobs from careers portal or handles network safely", async () => {
    const jobs = await fetchRakutenJobs("QA");
    expect(Array.isArray(jobs)).toBe(true);
    if (jobs.length > 0) {
      const first = jobs[0];
      expect(first.company).toBe("Rakuten");
      expect(first.url).toContain("rakuten.careers");
    }
  });
});
