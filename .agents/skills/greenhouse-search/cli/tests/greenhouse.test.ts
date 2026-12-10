import { describe, expect, it } from "bun:test";
import { parseGreenhouseJobUrl, stripHtml, parseDate } from "../src/helpers.ts";

describe("greenhouse-search helpers", () => {
  it("parses job-boards.greenhouse.io URLs correctly", () => {
    const res = parseGreenhouseJobUrl("https://job-boards.greenhouse.io/figma/jobs/5426468004");
    expect(res).not.toBeNull();
    expect(res?.board).toBe("figma");
    expect(res?.id).toBe("5426468004");
  });

  it("parses boards.greenhouse.io URLs correctly", () => {
    const res = parseGreenhouseJobUrl("https://boards.greenhouse.io/stripe/jobs/123456");
    expect(res).not.toBeNull();
    expect(res?.board).toBe("stripe");
    expect(res?.id).toBe("123456");
  });

  it("parses embed greenhouse URLs correctly", () => {
    const res = parseGreenhouseJobUrl("https://boards.greenhouse.io/embed/job_app?for=airbnb&token=999888");
    expect(res).not.toBeNull();
    expect(res?.board).toBe("airbnb");
    expect(res?.id).toBe("999888");
  });

  it("parses shorthand identifiers correctly", () => {
    const res1 = parseGreenhouseJobUrl("datadog/jobs/777666");
    expect(res1?.board).toBe("datadog");
    expect(res1?.id).toBe("777666");

    const res2 = parseGreenhouseJobUrl("reddit/888999");
    expect(res2?.board).toBe("reddit");
    expect(res2?.id).toBe("888999");
  });

  it("returns null for non-greenhouse or invalid URLs", () => {
    expect(parseGreenhouseJobUrl("https://example.com/jobs/123")).toBeNull();
    expect(parseGreenhouseJobUrl("just-a-string")).toBeNull();
  });

  it("strips HTML tags and decodes common entities", () => {
    const raw = "<p>Join our team &amp; build &lt;great&gt; products! &quot;Awesome&quot;</p>";
    const clean = stripHtml(raw);
    expect(clean).toBe('Join our team & build <great> products! "Awesome"');
  });

  it("parses ISO dates to YYYY-MM-DD", () => {
    expect(parseDate("2026-10-04T12:34:56-04:00")).toBe("2026-10-04");
    expect(parseDate("invalid")).toBeNull();
    expect(parseDate(null)).toBeNull();
  });
});
