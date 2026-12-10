import { describe, expect, it } from "bun:test";
import { parseJobCards, parseDetail } from "../src/helpers.ts";

describe("japandev-search parser", () => {
  it("parses job item cards from HTML snippet", () => {
    const htmlSnippet = `
      <div class="job-item__inner">
        <div class="job-item__data">
          <a href="/jobs/sampleco/sample-qa-engineer" class="job-item__title">Senior QA Engineer</a>
          <img alt="Sample Co" />
        </div>
        <div>
          <span>¥8M ~ ¥11M</span>
          <span>Apply from Abroad</span>
        </div>
      </div>
    `;
    const results = parseJobCards(htmlSnippet);
    expect(results.length).toBe(1);
    expect(results[0].title).toBe("Senior QA Engineer");
    expect(results[0].company).toBe("Sample Co");
    expect(results[0].salary).toBe("¥8M ~ ¥11M");
    expect(results[0].url).toBe("https://japan-dev.com/jobs/sampleco/sample-qa-engineer");
    expect(results[0].tags).toContain("Apply from Abroad");
  });

  it("extracts details from JSON-LD schema", () => {
    const html = `
      <html>
        <head>
          <script type="application/ld+json">
            {
              "@context": "https://schema.org",
              "@type": "JobPosting",
              "title": "Lead SDET",
              "hiringOrganization": { "name": "Tokyo FinTech" },
              "datePosted": "2026-09-20",
              "description": "<p>Lead our payment automation infrastructure.</p>"
            }
          </script>
        </head>
      </html>
    `;
    const detail = parseDetail(html, "https://japan-dev.com/jobs/1", "1");
    expect(detail.title).toBe("Lead SDET");
    expect(detail.company).toBe("Tokyo FinTech");
    expect(detail.date).toBe("2026-09-20");
    expect(detail.description).toContain("Lead our payment automation infrastructure.");
  });
});
