import {
  type StandardJobCard,
  type GreenhouseJobSummary,
  CURATED_TECH_BOARDS,
  fetchWithRetry,
  stripHtml,
  parseDate
} from "../helpers.ts";

export interface SearchOptions {
  board?: string;
  query?: string;
  location?: string;
  jobage?: number;
  limit?: number;
  format?: "json" | "table" | "plain";
}

async function fetchBoardJobs(boardToken: string): Promise<Array<{ job: GreenhouseJobSummary; board: string }>> {
  const token = boardToken.trim().toLowerCase();
  const url = `https://boards-api.greenhouse.io/v1/boards/${encodeURIComponent(token)}/jobs?content=true`;

  try {
    const res = await fetchWithRetry(url);
    if (!res.ok) {
      return [];
    }
    const data = (await res.json()) as { jobs?: GreenhouseJobSummary[] };
    const jobs = data.jobs || [];
    return jobs.map((job) => ({ job, board: token }));
  } catch {
    return [];
  }
}

export async function runSearch(options: SearchOptions): Promise<void> {
  let boardsToSearch: string[] = [];

  if (options.board) {
    boardsToSearch = options.board
      .split(",")
      .map((b) => b.trim().toLowerCase())
      .filter(Boolean);
  } else {
    boardsToSearch = CURATED_TECH_BOARDS;
  }

  // Concurrently fetch board listings with concurrency control
  const fetchPromises = boardsToSearch.map((b) => fetchBoardJobs(b));
  const boardResults = await Promise.all(fetchPromises);
  const allEntries = boardResults.flat();

  const queryTerms = options.query
    ? options.query.toLowerCase().split(/\s+/).filter(Boolean)
    : [];
  const locTerm = options.location ? options.location.toLowerCase().trim() : null;
  const now = Date.now();
  const maxAgeMs = options.jobage ? options.jobage * 24 * 60 * 60 * 1000 : null;

  const filteredCards: StandardJobCard[] = [];

  for (const { job, board } of allEntries) {
    const title = job.title || "Untitled";
    const locName = job.location?.name || "Unspecified";
    const content = job.content ? stripHtml(job.content) : "";
    const deptNames = (job.departments || []).map((d) => d.name).join(" ");
    const officeNames = (job.offices || []).map((o) => o.name).join(" ");

    // Age filter
    if (maxAgeMs && job.updated_at) {
      const updatedTime = new Date(job.updated_at).getTime();
      if (!isNaN(updatedTime) && now - updatedTime > maxAgeMs) {
        continue;
      }
    }

    // Location filter
    if (locTerm) {
      const matchLoc =
        locName.toLowerCase().includes(locTerm) ||
        officeNames.toLowerCase().includes(locTerm) ||
        content.toLowerCase().includes(locTerm);
      if (!matchLoc) {
        continue;
      }
    }

    // Query filter
    if (queryTerms.length > 0) {
      const titleAndDept = `${title} ${deptNames} ${officeNames}`.toLowerCase();
      const termRegex = (term: string) => {
        const escaped = term.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
        return new RegExp(`\\b${escaped}\\b`, "i");
      };
      const isTitleOrDeptMatch = queryTerms.every((t) => termRegex(t).test(titleAndDept));
      const isContentMatch = queryTerms.every((t) => termRegex(t).test(`${titleAndDept} ${content}`));

      if (!isTitleOrDeptMatch && !isContentMatch) {
        continue;
      }
    }

    const companyCapitalized = board.charAt(0).toUpperCase() + board.slice(1);
    const standardCard: StandardJobCard = {
      id: `${board}/${job.id}`,
      title,
      company: companyCapitalized,
      location: locName,
      date: parseDate(job.updated_at),
      deadline: null,
      url: job.absolute_url || `https://job-boards.greenhouse.io/${board}/jobs/${job.id}`,
      description: content || null
    };

    filteredCards.push(standardCard);
  }

  // Prioritize title matches if query was provided
  if (queryTerms.length > 0) {
    filteredCards.sort((a, b) => {
      const aTitle = a.title.toLowerCase();
      const bTitle = b.title.toLowerCase();
      const aMatches = queryTerms.every((t) => aTitle.includes(t));
      const bMatches = queryTerms.every((t) => bTitle.includes(t));
      if (aMatches && !bMatches) return -1;
      if (!aMatches && bMatches) return 1;
      return 0;
    });
  }

  // Cap limit
  const limit = options.limit && options.limit > 0 ? options.limit : 20;
  const results = filteredCards.slice(0, limit);

  const format = options.format || "json";

  if (format === "json") {
    console.log(
      JSON.stringify(
        {
          meta: {
            count: results.length,
            totalFound: filteredCards.length,
            boardsSearched: boardsToSearch.length
          },
          results
        },
        null,
        2
      )
    );
  } else if (format === "table") {
    if (results.length === 0) {
      console.log("No jobs found matching criteria.");
      return;
    }
    console.table(
      results.map((r) => ({
        ID: r.id,
        Title: r.title,
        Company: r.company,
        Location: r.location,
        Date: r.date || "N/A"
      }))
    );
  } else {
    // plain
    for (const r of results) {
      console.log(`[${r.company}] ${r.title}`);
      console.log(`  Location: ${r.location}`);
      console.log(`  Date:     ${r.date || "N/A"}`);
      console.log(`  URL:      ${r.url}`);
      console.log("");
    }
  }
}
