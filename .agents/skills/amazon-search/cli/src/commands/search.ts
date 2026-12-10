import {
  fetchJson,
  buildSearchUrl,
  amazonJobToResult,
  type JobResult,
  writeError,
} from "../helpers.ts";

export interface SearchOptions {
  query?: string;
  location?: string;
  jobage?: number;
  limit?: number;
  format?: "json" | "table" | "plain";
}

export async function runSearch(options: SearchOptions): Promise<void> {
  const limit = options.limit && options.limit > 0 ? options.limit : 20;

  const url = buildSearchUrl({
    query: options.query,
    location: options.location,
    limit: Math.min(limit * 2, 100),
  });

  const response = await fetchJson(url);

  if (!response?.jobs || !Array.isArray(response.jobs)) {
    writeError("NO_DATA", "No job data returned from Amazon Jobs API");
  }

  let jobs: JobResult[] = response.jobs.map(amazonJobToResult);

  // Client-side location filter if specific region was requested (e.g. Europe)
  if (options.location) {
    const locLower = options.location.toLowerCase().trim();
    if (locLower === "europe") {
      const euCountries = ["deu", "gbr", "irl", "pol", "nld", "esp", "fra", "ita", "lux", "prt", "swe", "cze", "rou"];
      jobs = jobs.filter((j) => {
        const l = j.location.toLowerCase();
        return euCountries.some((c) => l.includes(c)) || l.includes("europe") || l.includes("germany") || l.includes("united kingdom") || l.includes("ireland");
      });
    } else if (locLower === "remote" || locLower === "virtual") {
      jobs = jobs.filter((j) => j.workMode === "remote" || j.location.toLowerCase().includes("virtual"));
    }
  }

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
        totalFromApi: response.hits || response.jobs.length,
      },
      results: sliced,
    };
    process.stdout.write(JSON.stringify(out, null, 2) + "\n");
    return;
  }

  if (format === "table") {
    if (sliced.length === 0) {
      console.log("No jobs found matching your criteria on Amazon Jobs.");
      return;
    }
    console.log(`Found ${sliced.length} job(s) on Amazon Jobs:\n`);
    console.log("| # | Title | Location | Date | URL |");
    console.log("|---|-------|----------|------|-----|");
    sliced.forEach((j, idx) => {
      const d = j.date || "N/A";
      console.log(`| ${idx + 1} | ${j.title} | ${j.location} | ${d} | ${j.url} |`);
    });
    return;
  }

  if (format === "plain") {
    if (sliced.length === 0) {
      console.log("No jobs found matching your criteria on Amazon Jobs.");
      return;
    }
    sliced.forEach((j, idx) => {
      console.log(`[${idx + 1}] ${j.title}`);
      console.log(`    Company:   Amazon`);
      console.log(`    Location:  ${j.location}`);
      console.log(`    Date:      ${j.date || "N/A"}`);
      console.log(`    URL:       ${j.url}`);
      if (j.snippet) console.log(`    ${j.snippet}`);
      console.log("");
    });
    return;
  }
}
