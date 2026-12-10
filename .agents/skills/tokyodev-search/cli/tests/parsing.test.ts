import { describe, expect, it } from "bun:test";
import { parseJobCards, parseDetail } from "../src/helpers.ts";

describe("tokyodev-search parser", () => {
  it("parses company and job listings from HTML snippet", () => {
    const htmlSnippet = `
      <ul>
        <li id="company_sampleco">
          <h3>Sample Co</h3>
          <div>
            <a href="/companies/sampleco/jobs/senior-sdet">Senior SDET</a>
            <a href="/jobs/salary-data">¥9.0M ~ ¥12.0M</a>
            <a href="/jobs/apply-from-abroad">Apply from abroad</a>
          </div>
        </li>
      </ul>
    `;
    const results = parseJobCards(htmlSnippet);
    expect(results.length).toBe(1);
    expect(results[0].title).toBe("Senior SDET");
    expect(results[0].company).toBe("Sample Co");
    expect(results[0].salary).toBe("¥9.0M ~ ¥12.0M");
    expect(results[0].url).toBe("https://www.tokyodev.com/companies/sampleco/jobs/senior-sdet");
  });

  it("extracts details from JSON-LD schema", () => {
    const html = `
      <html>
        <head>
          <script type="application/ld+json">
            {
              "@context": "https://schema.org",
              "@type": "JobPosting",
              "title": "Staff QA Engineer",
              "hiringOrganization": { "name": "Tokyo Tech" },
              "datePosted": "2026-09-15T00:00:00Z",
              "description": "<p>Responsible for automation testing with Java and Playwright.</p>"
            }
          </script>
        </head>
      </html>
    `;
    const detail = parseDetail(html, "https://www.tokyodev.com/jobs/1", "1");
    expect(detail.title).toBe("Staff QA Engineer");
    expect(detail.company).toBe("Tokyo Tech");
    expect(detail.date).toBe("2026-09-15");
    expect(detail.description).toContain("automation testing with Java and Playwright");
  });
});
