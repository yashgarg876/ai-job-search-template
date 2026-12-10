import { fetchWithRetry, parseJobCards, type JobResult, writeError } from "../helpers.ts";

export interface SearchOptions {
  query?: string;
  applicantLocation?: string;
  limit?: number;
  format?: "json" | "table" | "plain";
}

export async function runSearch(options: SearchOptions): Promise<void> {
  const url = "https://japan-dev.com/jobs";

  const html = await fetchWithRetry(url);
  if (!html) {
    writeError("EMPTY_RESPONSE", `Received empty response from Japan Dev: ${url}`);
  }

  let jobs = parseJobCards(html);

  if (options.applicantLocation) {
    const locFilter = options.applicantLocation.toLowerCase();
    if (locFilter.includes("abroad") || locFilter === "apply_from_abroad") {
      jobs = jobs.filter((j) =>
        j.tags && j.tags.some((t) => t.toLowerCase().includes("abroad"))
      );
    } else if (locFilter.includes("resident")) {
      jobs = jobs.filter((j) =>
        j.tags && j.tags.some((t) => t.toLowerCase().includes("resident"))
      );
    }
  }

  if (options.query) {
    const qLower = options.query.toLowerCase();
    jobs = jobs.filter((j) =>
      j.title.toLowerCase().includes(qLower) ||
      j.company.toLowerCase().includes(qLower) ||
      (j.tags && j.tags.some((t) => t.toLowerCase().includes(qLower)))
    );
  }

  const limit = options.limit && options.limit > 0 ? options.limit : 20;
  const sliced = jobs.slice(0, limit);

  const format = options.format || "json";

  if (format === "json") {
    const out = {
      meta: {
        count: sliced.length,
        total: jobs.length,
        page: 1
      },
      results: sliced
    };
    process.stdout.write(JSON.stringify(out, null, 2) + "\n");
    return;
  }

  if (format === "table") {
    if (sliced.length === 0) {
      console.log("No jobs found matching your criteria.");
      return;
    }
    console.log(`Found ${sliced.length} job(s) on Japan Dev:\n`);
    console.log("| # | Title | Company | Salary | Location | URL |");
    console.log("|---|-------|---------|--------|----------|-----|");
    sliced.forEach((j, idx) => {
      const sal = j.salary || "N/A";
      console.log(`| ${idx + 1} | ${j.title} | ${j.company} | ${sal} | ${j.location} | ${j.url} |`);
    });
    return;
  }

  if (format === "plain") {
    sliced.forEach((j, idx) => {
      console.log(`[${idx + 1}] ${j.title} @ ${j.company}`);
      if (j.salary) console.log(`    Salary: ${j.salary}`);
      console.log(`    Location: ${j.location}`);
      console.log(`    URL: ${j.url}\n`);
    });
  }
}
