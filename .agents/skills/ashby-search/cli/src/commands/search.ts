import {
  type StandardJobCard,
  type AshbyJobSummary,
  CURATED_ASHBY_BOARDS,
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

async function fetchBoardJobs(boardToken: string): Promise<Array<{ job: AshbyJobSummary; board: string }>> {
  const token = boardToken.trim().toLowerCase();
  const url = `https://api.ashbyhq.com/posting-api/job-board/${encodeURIComponent(token)}`;

  try {
    const res = await fetchWithRetry(url);
    if (!res.ok) {
      return [];
    }
    const data = (await res.json()) as { jobs?: AshbyJobSummary[] };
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
    boardsToSearch = CURATED_ASHBY_BOARDS;
  }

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
    const locName = job.location || job.address?.postalAddress?.addressLocality || (job.isRemote ? "Remote" : "Unspecified");
    const dept = job.department || "";
    const team = job.team || "";
    const content = job.descriptionPlain || (job.descriptionHtml ? stripHtml(job.descriptionHtml) : "");

    // Age filter
    if (maxAgeMs && job.publishedAt) {
      const pubTime = new Date(job.publishedAt).getTime();
      if (!isNaN(pubTime) && now - pubTime > maxAgeMs) {
        continue;
      }
    }

    // Location filter
    if (locTerm) {
      const locMatch =
        locName.toLowerCase().includes(locTerm) ||
        (job.address?.postalAddress?.addressCountry || "").toLowerCase().includes(locTerm) ||
        content.toLowerCase().includes(locTerm);
      if (!locMatch) {
        continue;
      }
    }

    // Query filter
    if (queryTerms.length > 0) {
      const titleAndMeta = `${title} ${dept} ${team}`.toLowerCase();
      const termRegex = (term: string) => {
        const escaped = term.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
        return new RegExp(`\\b${escaped}\\b`, "i");
      };
      const isTitleOrMetaMatch = queryTerms.every((t) => termRegex(t).test(titleAndMeta));
      const isContentMatch = queryTerms.every((t) => termRegex(t).test(`${titleAndMeta} ${content}`));

      if (!isTitleOrMetaMatch && !isContentMatch) {
        continue;
      }
    }

    const company = board.charAt(0).toUpperCase() + board.slice(1);
    filteredCards.push({
      id: `${board}/${job.id}`,
      title,
      company,
      location: locName,
      date: parseDate(job.publishedAt),
      deadline: null,
      url: job.jobUrl || `https://jobs.ashbyhq.com/${board}/${job.id}`,
      description: content
    });

    if (options.limit && filteredCards.length >= options.limit) {
      break;
    }
  }

  const format = options.format || "json";

  if (format === "json") {
    console.log(
      JSON.stringify(
        {
          meta: {
            count: filteredCards.length,
            totalFound: filteredCards.length,
            boardsSearched: boardsToSearch.length
          },
          results: filteredCards
        },
        null,
        2
      )
    );
  } else if (format === "table") {
    if (filteredCards.length === 0) {
      console.log("No jobs matched your query.");
      return;
    }
    console.log(`Found ${filteredCards.length} job(s):\n`);
    for (const card of filteredCards) {
      console.log(`- ${card.title} (${card.company}) | ${card.location} | ${card.date || "N/A"}`);
      console.log(`  URL: ${card.url}\n`);
    }
  } else {
    for (const card of filteredCards) {
      console.log(`${card.title} at ${card.company} (${card.location}) - ${card.url}`);
    }
  }
}

