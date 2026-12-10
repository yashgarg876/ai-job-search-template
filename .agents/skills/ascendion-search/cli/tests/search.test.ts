import { describe, expect, it } from "bun:test";
import { runCLI, parseJSON } from "./helpers.ts";
import {
  cleanHtml,
  epochToIso,
  parsePositionId,
  positionToJobResult,
  positionToJobDetail,
  buildSearchUrl,
  buildDetailUrl,
} from "../src/helpers.ts";

describe("ascendion-search unit tests", () => {
  it("builds search API URL with correct query parameters", () => {
    const url = buildSearchUrl({
      query: "SDET",
      location: "Bangalore",
      workMode: "hybrid",
      start: 10,
      limit: 30,
    });
    expect(url).toContain("https://jobs.ascendion.com/api/pcsx/search");
    expect(url).toContain("domain=ascendion.com");
    expect(url).toContain("query=SDET");
    expect(url).toContain("location=Bangalore");
    expect(url).toContain("work_location_option=hybrid");
    expect(url).toContain("start=10");
    expect(url).toContain("limit=30");
  });

  it("builds detail API URL with position ID", () => {
    const url = buildDetailUrl("1970324837398784");
    expect(url).toBe(
      "https://jobs.ascendion.com/api/pcsx/position_details?domain=ascendion.com&position_id=1970324837398784"
    );
  });

  it("cleans HTML formatting properly", () => {
    const raw = "<p>Test <strong>role</strong></p><br/><li>Point 1</li>&amp; &#39;quotes&#39; &quot;double&quot;";
    const cleaned = cleanHtml(raw);
    expect(cleaned).toContain("Test role");
    expect(cleaned).toContain("- Point 1");
    expect(cleaned).toContain("& 'quotes' \"double\"");
    expect(cleaned).not.toContain("<p>");
  });

  it("converts epoch seconds to ISO date", () => {
    // 1700000000 = 2023-11-14T22:13:20Z
    expect(epochToIso(1700000000)).toBe("2023-11-14");
    expect(epochToIso(null)).toBeNull();
    expect(epochToIso(undefined)).toBeNull();
    expect(epochToIso(0)).toBeNull();
  });

  it("parses position IDs from ID string, URL, and handles invalid shapes", () => {
    expect(parsePositionId("1970324837398784")).toBe("1970324837398784");
    expect(parsePositionId("https://jobs.ascendion.com/careers/job/1970324837398784")).toBe(
      "1970324837398784"
    );
    expect(parsePositionId("https://jobs.ascendion.com/careers/job/1970324837398784?source=linkedin")).toBe(
      "1970324837398784"
    );
  });

  it("transforms raw position object to JobResult", () => {
    const rawPos = {
      id: 123456,
      name: "SDET Automation Lead",
      locations: ["Bangalore", "Karnataka", "India"],
      postedTs: 1700000000,
      positionUrl: "/careers/job/123456",
      workLocationOption: "hybrid",
      displayJobId: "ASC-101",
    };
    const res = positionToJobResult(rawPos);
    expect(res.id).toBe("123456");
    expect(res.title).toBe("SDET Automation Lead");
    expect(res.company).toBe("Ascendion");
    expect(res.location).toBe("Bangalore, Karnataka, India");
    expect(res.date).toBe("2023-11-14");
    expect(res.url).toBe("https://jobs.ascendion.com/careers/job/123456");
    expect(res.workMode).toBe("hybrid");
    expect(res.snippet).toBe("Job ID: ASC-101");
  });

  it("transforms empty raw position fields gracefully", () => {
    const rawPos = {
      id: 999999,
    };
    const res = positionToJobResult(rawPos);
    expect(res.id).toBe("999999");
    expect(res.title).toBe("Untitled");
    expect(res.location).toBe("Unknown");
    expect(res.date).toBeNull();
    expect(res.workMode).toBeNull();
    expect(res.snippet).toBeUndefined();
  });

  it("transforms position object to JobDetail", () => {
    const rawPos = {
      id: 123456,
      name: "Lead QA",
      jobDescription: "<p>Write test automation</p>",
      department: "Quality Engineering",
      atsJobId: "REQ-789",
    };
    const detail = positionToJobDetail(rawPos);
    expect(detail.id).toBe("123456");
    expect(detail.title).toBe("Lead QA");
    expect(detail.description).toBe("Write test automation");
    expect(detail.department).toBe("Quality Engineering");
    expect(detail.atsJobId).toBe("REQ-789");
  });
});

describe("ascendion-search CLI error contract tests", () => {
  it("outputs help message on --help and -h", () => {
    const res1 = runCLI(["--help"]);
    expect(res1.exitCode).toBe(0);
    expect(res1.stdout).toContain("Ascendion Job Search CLI");

    const res2 = runCLI(["-h"]);
    expect(res2.exitCode).toBe(0);
    expect(res2.stdout).toContain("Ascendion Job Search CLI");
  });

  it("exits with 1 on unknown command", () => {
    const { stderr, exitCode } = runCLI(["nonexistent"]);
    expect(exitCode).toBe(1);
    const err = JSON.parse(stderr);
    expect(err.code).toBe("UNKNOWN_COMMAND");
  });

  it("exits with 1 when detail is missing position ID", () => {
    const { stderr, exitCode } = runCLI(["detail"]);
    expect(exitCode).toBe(1);
    const err = JSON.parse(stderr);
    expect(err.code).toBe("MISSING_ARGUMENT");
  });

  it("exits with 1 on unknown search flag", () => {
    const { stderr, exitCode } = runCLI(["search", "--unknown-flag"]);
    expect(exitCode).toBe(1);
    const err = JSON.parse(stderr);
    expect(err.code).toBe("INVALID_ARGUMENT");
  });

  it("exits with 1 on invalid format flag", () => {
    const { stderr, exitCode } = runCLI(["search", "--format", "yaml"]);
    expect(exitCode).toBe(1);
    const err = JSON.parse(stderr);
    expect(err.code).toBe("INVALID_ARGUMENT");
  });
});

describe("ascendion-search CLI formatting and execution tests", () => {
  it("executes search query with JSON format", () => {
    const { stdout, exitCode } = runCLI(["search", "-q", "QA", "-n", "2", "--format", "json"]);
    expect(exitCode).toBe(0);
    const parsed = parseJSON(stdout);
    expect(parsed.meta).toBeDefined();
    expect(Array.isArray(parsed.results)).toBe(true);
    expect(parsed.results.length).toBeGreaterThan(0);
    expect(parsed.results[0].company).toBe("Ascendion");
  });

  it("executes search query with table format", () => {
    const { stdout, exitCode } = runCLI(["search", "-q", "QA", "-n", "2", "--format", "table"]);
    expect(exitCode).toBe(0);
    expect(stdout).toContain("| # | Title | Location | Work Mode | Date | URL |");
    expect(stdout).toContain("Ascendion");
  });

  it("executes search query with plain text format", () => {
    const { stdout, exitCode } = runCLI(["search", "-q", "QA", "-n", "2", "--format", "plain"]);
    expect(exitCode).toBe(0);
    expect(stdout).toContain("Company:   Ascendion");
    expect(stdout).toContain("URL:       https://jobs.ascendion.com");
  });

  it("executes detail lookup with valid ID in plain format", () => {
    const { stdout, exitCode } = runCLI(["detail", "1970324837398784", "--format", "plain"]);
    expect(exitCode).toBe(0);
    expect(stdout).toContain("Company:     Ascendion");
    expect(stdout).toContain("--- DESCRIPTION ---");
  });

  it("executes detail lookup with full URL in JSON format", () => {
    const { stdout, exitCode } = runCLI([
      "detail",
      "https://jobs.ascendion.com/careers/job/1970324837398784",
      "--format",
      "json",
    ]);
    expect(exitCode).toBe(0);
    const detail = parseJSON(stdout);
    expect(detail.id).toBe("1970324837398784");
    expect(detail.company).toBe("Ascendion");
    expect(detail.description).toBeDefined();
  });
});
