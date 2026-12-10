import {
  type StandardJobCard,
  type TargetCompany,
  TARGET_COMPANIES,
  fetchPayPayJobs,
  fetchWorkableJobs,
  fetchRakutenJobs,
  enrichRakutenDate
} from "../helpers.ts";

export interface SearchOptions {
  company?: string;
  query?: string;
  location?: string;
  jobage?: number;
  limit?: number;
  format?: "json" | "table" | "plain";
}

export async function runSearch(options: SearchOptions): Promise<void> {
  let companies: TargetCompany[] = [...TARGET_COMPANIES];

  if (options.company && options.company.toLowerCase().trim() !== "all") {
    const requested = options.company
      .toLowerCase()
      .split(",")
      .map((c) => c.trim())
      .filter((c): c is TargetCompany => TARGET_COMPANIES.includes(c as TargetCompany));

    if (requested.length > 0) {
      companies = requested;
    }
  }

  // Fetch concurrently from selected companies
  const fetchPromises: Promise<StandardJobCard[]>[] = companies.map((comp) => {
    switch (comp) {
      case "paypay":
        return fetchPayPayJobs();
      case "mercari":
        return fetchWorkableJobs("mercari", "Mercari", options.query || "");
      case "smartnews":
        return fetchWorkableJobs("smartnews", "SmartNews", options.query || "");
      case "caddi":
        return fetchWorkableJobs("caddi", "CADDi", options.query || "");
      case "rakuten":
        return fetchRakutenJobs(options.query || "");
    }
  });

  const allResults = await Promise.all(fetchPromises);
  const flattened = allResults.flat();

  const queryTerms = options.query
    ? options.query.toLowerCase().split(/\s+/).filter(Boolean)
    : [];
  const locTerm = options.location ? options.location.toLowerCase().trim() : null;
  const now = Date.now();
  // Default to 1 day (24 hrs) if not specified; pass --jobage 0 to search all history
  const ageDays = options.jobage !== undefined ? options.jobage : 1;
  const maxAgeMs = ageDays > 0 ? ageDays * 24 * 60 * 60 * 1000 : null;

  const candidates: StandardJobCard[] = [];

  for (const card of flattened) {
    // 1. Query filter
    if (queryTerms.length > 0) {
      const haystack = `${card.title} ${card.description || ""} ${(card.tags || []).join(" ")}`.toLowerCase();
      const allTermsMatch = queryTerms.every((term) => haystack.includes(term));
      if (!allTermsMatch) continue;
    }

    // 2. Location filter
    if (locTerm) {
      const locHaystack = card.location.toLowerCase();
      if (!locHaystack.includes(locTerm)) continue;
    }

    candidates.push(card);
  }

  // Enrich dates for candidate cards missing dates (e.g. Rakuten) before age check
  const undatedCandidates = candidates.filter((c) => !c.date);
  if (undatedCandidates.length > 0) {
    await Promise.all(undatedCandidates.slice(0, 15).map((c) => enrichRakutenDate(c)));
  }

  // 3. Age filter (24h default / strict recency)
  const filteredCards: StandardJobCard[] = [];
  for (const card of candidates) {
    if (maxAgeMs !== null) {
      if (!card.date) {
        // Exclude undated roles when recency filter is active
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
            companiesSearched: companies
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
      console.log("No matching roles found across target Japanese companies.");
      return;
    }
    for (const j of results) {
      console.log(`[${j.company}] ${j.title}`);
      console.log(`  Location: ${j.location}`);
      if (j.date) console.log(`  Date: ${j.date}`);
      console.log(`  Apply: ${j.url}`);
      console.log("");
    }
    return;
  }

  if (format === "table") {
    if (results.length === 0) {
      console.log("No matching roles found across target Japanese companies.");
      return;
    }
    console.log(
      `${"Company".padEnd(12)} | ${"Title".padEnd(45)} | ${"Location".padEnd(20)} | URL`
    );
    console.log("-".repeat(110));
    for (const j of results) {
      const comp = j.company.slice(0, 10).padEnd(12);
      const title = j.title.slice(0, 43).padEnd(45);
      const loc = j.location.slice(0, 18).padEnd(20);
      console.log(`${comp} | ${title} | ${loc} | ${j.url}`);
    }
    console.log(`\nTotal: ${results.length} of ${filteredCards.length} roles shown.`);
  }
}
