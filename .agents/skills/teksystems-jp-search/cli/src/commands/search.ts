import { fetchUrl, parseJobCards, type JobResult, writeError } from "../helpers.ts";

export interface SearchOptions {
  query?: string;
  location?: string;
  jobage?: number;
  page?: number;
  limit?: number;
  format?: "json" | "table" | "plain";
}

export async function runSearch(options: SearchOptions): Promise<void> {
  const baseUrl = "https://jobs.en-jp.teksystems.com";

  // Step 1: Discover dynamic action URL and get initial session cookies
  const homeRes = await fetchUrl("https://jobs.en-jp.teksystems.com/");
  if (!homeRes.text) {
    writeError("EMPTY_RESPONSE", `Received empty response from TEKsystems Japan: ${baseUrl}`);
  }

  const actionMatch = homeRes.text.match(/action="(\/l\/recruiting\/jobsearchaction\/[^"]+)"/);
  if (!actionMatch) {
    writeError("ENDPOINT_NOT_FOUND", "Could not locate dynamic job search endpoint on TEKsystems Japan homepage");
  }

  const actionPath = actionMatch[1];
  const pageNum = options.page && options.page > 0 ? options.page : 1;
  const queryParam = options.query ? encodeURIComponent(options.query) : "";

  const searchUrl = `${baseUrl}${actionPath}?term=${queryParam}&page=${pageNum}`;

  // Step 2: Fetch search results
  const searchRes = await fetchUrl(searchUrl, homeRes.cookie);
  if (!searchRes.text) {
    writeError("EMPTY_RESPONSE", `Received empty response from search query: ${searchUrl}`);
  }

  let jobs = parseJobCards(searchRes.text);

  // Step 3: Client-side filtering
  if (options.location) {
    const locLower = options.location.toLowerCase();
    jobs = jobs.filter((j) => j.location.toLowerCase().includes(locLower));
  }

  if (options.jobage && options.jobage > 0) {
    const cutoff = Date.now() - options.jobage * 86400000;
    jobs = jobs.filter((j) => {
      if (!j.date) return true; // keep if unknown to avoid false drops
      const jobTime = new Date(j.date).getTime();
      return isNaN(jobTime) || jobTime >= cutoff;
    });
  }

  const limit = options.limit && options.limit > 0 ? options.limit : 20;
  const sliced = jobs.slice(0, limit);
  const format = options.format || "json";

  if (format === "json") {
    const out = {
      meta: {
        count: sliced.length,
        total: jobs.length,
        page: pageNum
      },
      results: sliced
    };
    process.stdout.write(JSON.stringify(out, null, 2) + "\n");
    return;
  }

  if (format === "table") {
    if (sliced.length === 0) {
      console.log("No jobs found matching your criteria on TEKsystems Japan.");
      return;
    }
    console.log(`Found ${sliced.length} job(s) on TEKsystems Japan:\n`);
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
      console.log("No jobs found matching your criteria on TEKsystems Japan.");
      return;
    }
    sliced.forEach((j, idx) => {
      console.log(`[${idx + 1}] ${j.title}`);
      console.log(`    Company:  ${j.company}`);
      console.log(`    Location: ${j.location}`);
      console.log(`    Date:     ${j.date || "N/A"}`);
      if (j.snippet) console.log(`    Summary:  ${j.snippet}`);
      console.log(`    URL:      ${j.url}\n`);
    });
  }
}
