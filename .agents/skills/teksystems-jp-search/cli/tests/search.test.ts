import { describe, expect, it } from "bun:test";
import { runCLI, parseJSON } from "./helpers.ts";
import { parseJobCards, parseDetail, cleanHtml, normalizeDate } from "../src/helpers.ts";

describe("teksystems-jp-cli unit tests", () => {
  it("normalizes DD/MM/YYYY dates to ISO format", () => {
    expect(normalizeDate("15/10/2026")).toBe("2026-10-15");
    expect(normalizeDate("03/06/2026")).toBe("2026-06-03");
  });

  it("cleans HTML entities and tags", () => {
    const raw = "<p>Hello &amp; welcome to &#39;TEKsystems&#39;!</p>";
    expect(cleanHtml(raw)).toBe("Hello & welcome to 'TEKsystems'!");
  });

  it("parses job card HTML properly", () => {
    const htmlSnippet = `
      <ul id="jobListings">
        <li class="infinitescroll-item">
          <a href="/job/qa-lead/b4d7c091-c949-11f1-ab76-02420a6c7775?showExpired=true">
            <span class="span10 job-name">QA Automation Lead</span>
            <div class="custom-vspace"></div>
            <div>Build and lead automation function.</div>
            <div class="res_mobile">
              <strong class="local">Location: </strong>Tokyo, Japan<br/>
              <strong class="local">Date Posted: </strong> 15/10/2026
            </div>
          </a>
        </li>
      </ul>
    `;
    const jobs = parseJobCards(htmlSnippet);
    expect(jobs.length).toBe(1);
    expect(jobs[0].title).toBe("QA Automation Lead");
    expect(jobs[0].id).toBe("b4d7c091-c949-11f1-ab76-02420a6c7775");
    expect(jobs[0].location).toBe("Tokyo, Japan");
    expect(jobs[0].date).toBe("2026-10-15");
    expect(jobs[0].url).toBe("https://jobs.en-jp.teksystems.com/job/qa-lead/b4d7c091-c949-11f1-ab76-02420a6c7775");
  });

  it("parses job detail from JSON-LD", () => {
    const html = `
      <html>
        <head>
          <script type="application/ld+json">
            {
              "@type": "JobPosting",
              "title": "SDET Engineer",
              "hiringOrganization": { "name": "TEKsystems Japan" },
              "datePosted": "2026-10-10",
              "description": "<p>Build Appium and Selenium frameworks.</p>",
              "jobLocation": { "address": { "addressLocality": "Tokyo" } }
            }
          </script>
        </head>
      </html>
    `;
    const detail = parseDetail(html, "https://jobs.en-jp.teksystems.com/job/1", "1");
    expect(detail.title).toBe("SDET Engineer");
    expect(detail.company).toBe("TEKsystems Japan");
    expect(detail.location).toBe("Tokyo, Japan");
    expect(detail.description).toContain("Build Appium and Selenium frameworks.");
  });
});

describe("teksystems-jp-cli live CLI smoke test", () => {
  it("exits with 1 and error JSON when missing argument for detail", async () => {
    const res = await runCLI(["detail"]);
    expect(res.exitCode).toBe(1);
    const err = JSON.parse(res.stderr);
    expect(err.code).toBe("MISSING_ARGUMENT");
  });

  it("exits with 1 on unknown command", async () => {
    const res = await runCLI(["foobar"]);
    expect(res.exitCode).toBe(1);
    const err = JSON.parse(res.stderr);
    expect(err.code).toBe("UNKNOWN_COMMAND");
  });

  it("searches QA jobs and returns valid results when network available", async () => {
    const res = await runCLI(["search", "-q", "QA", "--limit", "3", "--format", "json"]);
    if (res.exitCode !== 0) {
      // In CI environments where external network to TEKsystems may be geo-blocked or rate-limited
      const err = JSON.parse(res.stderr || "{}");
      expect(["FETCH_FAILED", "EMPTY_RESPONSE", "ENDPOINT_NOT_FOUND"]).toContain(err.code);
      return;
    }
    expect(res.exitCode).toBe(0);
    const parsed = parseJSON<any>(res);
    expect(parsed.meta).toBeDefined();
    expect(Array.isArray(parsed.results)).toBe(true);
    if (parsed.results.length > 0) {
      const first = parsed.results[0];
      expect(first.title).toBeDefined();
      expect(first.url).toContain("teksystems.com");
    }
  }, 20000);
});
