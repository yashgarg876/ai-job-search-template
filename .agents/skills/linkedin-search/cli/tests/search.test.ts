import { afterEach, describe, expect, test } from "bun:test";
import { runSearch } from "../src/commands/search";

const originalFetch = globalThis.fetch;
const originalStdoutWrite = process.stdout.write;

function searchCard(id: string, title: string): string {
  return `<li>
    <div data-entity-urn="urn:li:jobPosting:${id}">
      <a class="base-card__full-link" href="https://www.linkedin.com/jobs/view/${id}"></a>
      <h3 class="base-search-card__title">${title}</h3>
    </div>
  </li>`;
}

afterEach(() => {
  globalThis.fetch = originalFetch;
  process.stdout.write = originalStdoutWrite;
});

describe("runSearch", () => {
  test("--limit 0 emits zero results", async () => {
    globalThis.fetch = (async () => new Response(searchCard("123456", "Engineer"))) as unknown as typeof fetch;

    let stdout = "";
    process.stdout.write = ((chunk: string | Uint8Array) => {
      stdout += chunk.toString();
      return true;
    }) as typeof process.stdout.write;

    const code = await runSearch({
      location: "Copenhagen, Denmark",
      jobage: 9999,
      page: 1,
      limit: 0,
      format: "json",
    });

    expect(code).toBe(0);
    expect(JSON.parse(stdout).results).toHaveLength(0);
  });

  test("--jobage-minutes 30 constructs f_TPR=r1800 in the request URL", async () => {
    let capturedUrl = "";
    globalThis.fetch = (async (input: RequestInfo | URL) => {
      capturedUrl = typeof input === "string" ? input : input.toString();
      return new Response("");
    }) as typeof fetch;

    const code = await runSearch({
      location: "Remote",
      jobage: 9999,
      jobageMinutes: 30,
      page: 1,
      format: "json",
    });

    expect(code).toBe(0);
    expect(capturedUrl).toContain("f_TPR=r1800");
  });

  test("auto-paginates when limit > 10 across multiple pages", async () => {
    const urlsCalled: string[] = [];
    globalThis.fetch = (async (input: RequestInfo | URL) => {
      const url = typeof input === "string" ? input : input.toString();
      urlsCalled.push(url);
      if (url.includes("start=0")) {
        // Return 10 distinct job cards for page 1
        const cards = Array.from({ length: 10 }, (_, i) => searchCard(`100${i}`, `Job ${i}`)).join("\n");
        return new Response(`<ul>${cards}</ul>`);
      } else if (url.includes("start=10")) {
        // Return 10 distinct job cards for page 2
        const cards = Array.from({ length: 10 }, (_, i) => searchCard(`200${i}`, `Job 1${i}`)).join("\n");
        return new Response(`<ul>${cards}</ul>`);
      }
      return new Response("<ul></ul>");
    }) as typeof fetch;

    let stdout = "";
    process.stdout.write = ((chunk: string | Uint8Array) => {
      stdout += chunk.toString();
      return true;
    }) as typeof process.stdout.write;

    const code = await runSearch({
      location: "India",
      jobage: 9999,
      page: 1,
      limit: 20,
      format: "json",
    });

    expect(code).toBe(0);
    expect(urlsCalled.length).toBe(2);
    expect(urlsCalled[0]).toContain("start=0");
    expect(urlsCalled[1]).toContain("start=10");
    const data = JSON.parse(stdout);
    expect(data.results).toHaveLength(20);
    expect(data.meta.count).toBe(20);
  });

  test("returns partial results gracefully if page 2 fails with network error", async () => {
    globalThis.fetch = (async (input: RequestInfo | URL) => {
      const url = typeof input === "string" ? input : input.toString();
      if (url.includes("start=0")) {
        const cards = Array.from({ length: 10 }, (_, i) => searchCard(`100${i}`, `Job ${i}`)).join("\n");
        return new Response(`<ul>${cards}</ul>`);
      }
      throw new Error("Temporary network glitch");
    }) as typeof fetch;

    let stdout = "";
    process.stdout.write = ((chunk: string | Uint8Array) => {
      stdout += chunk.toString();
      return true;
    }) as typeof process.stdout.write;

    const code = await runSearch({
      location: "India",
      jobage: 9999,
      page: 1,
      limit: 20,
      format: "json",
    });

    // Emits the 10 results gathered from page 1 rather than crashing
    expect(code).toBe(0);
    const data = JSON.parse(stdout);
    expect(data.results).toHaveLength(10);
  });
});
