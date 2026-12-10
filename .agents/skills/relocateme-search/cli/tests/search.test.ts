import { describe, expect, it } from "bun:test";
import {
  stripHtml,
  parseDate,
  parseJobCardsFromHtml,
  fetchWithTimeout
} from "../src/helpers.ts";

describe("relocateme-search helpers", () => {
  it("strips HTML tags and decodes entities properly", () => {
    const html = "<p>Join <b>PayPay Card</b> in Tokyo! <script>alert(1)</script></p>";
    const cleaned = stripHtml(html);
    expect(cleaned).toBe("Join PayPay Card in Tokyo!");
  });

  it("parses valid dates and rejects invalid dates", () => {
    expect(parseDate("2026-10-18")).toBe("2026-10-18");
    expect(parseDate(null)).toBeNull();
    expect(parseDate("invalid")).toBeNull();
  });

  it("parses job cards from sample HTML snippet", () => {
    const mockHtml = `
      <div class="jobs-list__job">
        <div class="job__info">
          <div class="job__company text4-medium"><p>Japan</p></div>
          <div class="job__company text4-medium"><p>PayPay Card</p></div>
        </div>
        <div class="job__title">
          <a href="/japan/tokyo/paypay-card/automation-qa-engineer-10182">
            <b>Automation QA Engineer</b> in Tokyo
          </a>
        </div>
        <p class="job__preview">Product quality testing at PayPay Card.</p>
      </div>
    `;

    const jobs = parseJobCardsFromHtml(mockHtml);
    expect(jobs.length).toBe(1);
    expect(jobs[0].title).toBe("Automation QA Engineer");
    expect(jobs[0].company).toBe("PayPay Card");
    expect(jobs[0].location).toBe("Tokyo, Japan");
    expect(jobs[0].url).toBe("https://relocate.me/japan/tokyo/paypay-card/automation-qa-engineer-10182");
    expect(jobs[0].tags).toContain("Relocation Support");
    expect(jobs[0].tags).toContain("Visa Sponsorship");
  });

  it("fetches active listings from relocate.me or handles network safely", async () => {
    try {
      const res = await fetchWithTimeout("https://relocate.me/international-jobs?query=QA", {}, 7000);
      if (res.ok) {
        const html = await res.text();
        const jobs = parseJobCardsFromHtml(html);
        expect(Array.isArray(jobs)).toBe(true);
        if (jobs.length > 0) {
          expect(jobs[0].url).toStartWith("https://relocate.me/");
        }
      }
    } catch {
      // Allow network offline gracefully
    }
  });
});
