import {
  type StandardJobCard,
  fetchWithTimeout,
  parseJobCardsFromHtml,
  enrichJobDate
} from "../helpers.ts";

export interface SearchOptions {
  query?: string;
  country?: string;
  location?: string;
  jobage?: number;
  limit?: number;
  format?: "json" | "table" | "plain";
}

export async function runSearch(options: SearchOptions): Promise<void> {
  const query = options.query?.trim() || "";
  const country = options.country?.trim() || "";

  // Build target search URLs for pages 1 and 2
  const buildPageUrl = (page: number) => {
    const params = new URLSearchParams();
    if (query) params.set("query", query);
    if (country) params.set("country", country);
    if (page > 1) params.set("page", String(page));
    const qs = params.toString();
    return `https://relocate.me/international-jobs${qs ? `?${qs}` : ""}`;
  };

  const pagesToFetch = [buildPageUrl(1), buildPageUrl(2)];
  const pageResponses = await Promise.all(
    pagesToFetch.map(async (url) => {
      try {
        const res = await fetchWithTimeout(url);
        if (!res.ok) return [];
        const html = await res.text();
        return parseJobCardsFromHtml(html);
      } catch {
        return [];
      }
    })
  );

  const rawJobs = pageResponses.flat();

  // Deduplicate by URL/ID
  const seenIds = new Set<string>();
  const uniqueJobs: StandardJobCard[] = [];
  for (const j of rawJobs) {
    if (!seenIds.has(j.id)) {
      seenIds.add(j.id);
      uniqueJobs.push(j);
    }
  }

  const queryTerms = query
    ? query.toLowerCase().split(/\s+/).filter(Boolean)
    : [];
  const locTerm = options.location ? options.location.toLowerCase().trim() : null;
  const now = Date.now();
  // Default to 1 day (24 hrs) if not specified; pass --jobage 0 for all historical roles
  const ageDays = options.jobage !== undefined ? options.jobage : 1;
  const maxAgeMs = ageDays > 0 ? ageDays * 24 * 60 * 60 * 1000 : null;

  // 1. Query & Location Filtering
  const candidates: StandardJobCard[] = [];
  for (const card of uniqueJobs) {
    if (queryTerms.length > 0) {
      const haystack = `${card.title} ${card.description || ""} ${(card.tags || []).join(" ")}`.toLowerCase();
      const allTermsMatch = queryTerms.every((term) => haystack.includes(term));
      if (!allTermsMatch) continue;
    }

    if (locTerm) {
      const locHaystack = card.location.toLowerCase();
      if (!locHaystack.includes(locTerm)) continue;
    }

    candidates.push(card);
  }

  // 2. Concurrently enrich dates & direct apply URLs on matching candidate cards
  if (candidates.length > 0) {
    await Promise.all(candidates.slice(0, 20).map((c) => enrichJobDate(c)));
  }

  // 3. Strict Recency / Age Filter
  const filteredCards: StandardJobCard[] = [];
  for (const card of candidates) {
    if (maxAgeMs !== null) {
      if (!card.date) {
        // Discard undated roles when recency filter is active
        continue;
      }
      const cardTime = new Date(card.date).getTime();
      if (isNaN(cardTime) || now - cardTime > maxAgeMs) {
        continue;
      }
    }
    filteredCards.push(card);
  }

  const limit = options.limit && options.limit > 0 ? options.limit : 30;
  const results = filteredCards.slice(0, limit);
  const format = options.format || "json";

  if (format === "json") {
    console.log(
      JSON.stringify(
        {
          meta: {
            count: results.length,
            totalFound: filteredCards.length,
            portal: "relocate.me",
            jobageDays: ageDays
          },
          results
        },
        null,
        2
      )
    );
    return;
  }

  if (format === "plain") {
    if (results.length === 0) {
      console.log("No matching roles found on Relocate.me.");
      return;
    }
    for (const j of results) {
      console.log(`[${j.company}] ${j.title}`);
      console.log(`  Location: ${j.location}`);
      if (j.date) console.log(`  Date: ${j.date}`);
      if (j.applyUrl) console.log(`  Direct Apply: ${j.applyUrl}`);
      console.log(`  Relocate.me URL: ${j.url}`);
      console.log("");
    }
    return;
  }

  if (format === "table") {
    if (results.length === 0) {
      console.log("No matching roles found on Relocate.me.");
      return;
    }
    console.log(
      `${"Company".padEnd(16)} | ${"Title".padEnd(38)} | ${"Location".padEnd(22)} | Apply URL`
    );
    console.log("-".repeat(110));
    for (const j of results) {
      const comp = j.company.slice(0, 14).padEnd(16);
      const title = j.title.slice(0, 36).padEnd(38);
      const loc = j.location.slice(0, 20).padEnd(22);
      console.log(`${comp} | ${title} | ${loc} | ${j.applyUrl || j.url}`);
    }
    console.log(`\nTotal: ${results.length} of ${filteredCards.length} roles shown.`);
  }
}
