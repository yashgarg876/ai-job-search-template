import {
  fetchJson,
  buildSearchUrl,
  positionToJobResult,
  type JobResult,
  writeError,
  epochToIso,
} from "../helpers.ts";

export interface SearchOptions {
  query?: string;
  location?: string;
  workMode?: string;
  jobage?: number;
  limit?: number;
  format?: "json" | "table" | "plain";
}

export async function runSearch(options: SearchOptions): Promise<void> {
  const limit = options.limit && options.limit > 0 ? options.limit : 20;

  const url = buildSearchUrl({
    query: options.query,
    location: options.location,
    workMode: options.workMode,
    start: 0,
    limit: Math.min(limit, 100), // Eightfold caps at 100 per request
  });

  const response = await fetchJson(url);

  if (!response?.data?.positions) {
    writeError("NO_DATA", "No position data returned from Ascendion API");
  }

  let jobs: JobResult[] = response.data.positions.map(positionToJobResult);

  // Client-side jobage filter
  if (options.jobage && options.jobage > 0) {
    const cutoff = Date.now() - options.jobage * 86400000;
    jobs = jobs.filter((j) => {
      if (!j.date) return true;
      const jobTime = new Date(j.date).getTime();
      return isNaN(jobTime) || jobTime >= cutoff;
    });
  }

  const sliced = jobs.slice(0, limit);
  const format = options.format || "json";

  if (format === "json") {
    const out = {
      meta: {
        count: sliced.length,
        totalFromApi: response.data.positions.length,
      },
      results: sliced,
    };
    process.stdout.write(JSON.stringify(out, null, 2) + "\n");
    return;
  }

  if (format === "table") {
    if (sliced.length === 0) {
      console.log("No jobs found matching your criteria on Ascendion.");
      return;
    }
    console.log(`Found ${sliced.length} job(s) on Ascendion:\n`);
    console.log("| # | Title | Location | Work Mode | Date | URL |");
    console.log("|---|-------|----------|-----------|------|-----|");
    sliced.forEach((j, idx) => {
      const d = j.date || "N/A";
      const wm = j.workMode || "N/A";
      console.log(`| ${idx + 1} | ${j.title} | ${j.location} | ${wm} | ${d} | ${j.url} |`);
    });
    return;
  }

  if (format === "plain") {
    if (sliced.length === 0) {
      console.log("No jobs found matching your criteria on Ascendion.");
      return;
    }
    sliced.forEach((j, idx) => {
      console.log(`[${idx + 1}] ${j.title}`);
      console.log(`    Company:   Ascendion`);
      console.log(`    Location:  ${j.location}`);
      console.log(`    Work Mode: ${j.workMode || "N/A"}`);
      console.log(`    Date:      ${j.date || "N/A"}`);
      if (j.snippet) console.log(`    ${j.snippet}`);
      console.log(`    URL:       ${j.url}\n`);
    });
  }
}
