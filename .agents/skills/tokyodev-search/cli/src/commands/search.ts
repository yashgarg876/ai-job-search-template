import { fetchWithRetry, parseJobCards, type JobResult, writeError } from "../helpers.ts";

export interface SearchOptions {
  query?: string;
  category?: string;
  applicantLocation?: string;
  salary?: string;
  limit?: number;
  format?: "json" | "table" | "plain";
}

export async function runSearch(options: SearchOptions): Promise<void> {
  const params = new URLSearchParams();

  if (options.query) {
    params.append("query[]", options.query);
  }
  if (options.category) {
    params.append("category[]", options.category);
  }
  if (options.applicantLocation) {
    params.append("applicant_location[]", options.applicantLocation);
  }
  if (options.salary) {
    params.append("salary", options.salary);
  }

  const queryString = params.toString();
  const url = `https://www.tokyodev.com/jobs${queryString ? `?${queryString}` : ""}`;

  const html = await fetchWithRetry(url);
  if (!html) {
    writeError("EMPTY_RESPONSE", `Received empty response from TokyoDev: ${url}`);
  }

  let jobs = parseJobCards(html);

  // If query is provided, refine filtering if needed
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
    console.log(`Found ${sliced.length} job(s) on TokyoDev:\n`);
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
