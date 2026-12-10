import {
  fetchWithTimeout,
  stripHtml,
  parseDate,
  writeJsonError
} from "../helpers.ts";

export interface DetailOptions {
  format?: "plain" | "json";
}

export async function runDetail(idOrUrl: string, options: DetailOptions): Promise<void> {
  const clean = idOrUrl.trim();
  let targetUrl = clean;
  if (!clean.startsWith("http")) {
    const slug = clean.startsWith("/") ? clean.slice(1) : clean;
    targetUrl = `https://relocate.me/${slug}`;
  }

  const res = await fetchWithTimeout(targetUrl);
  if (!res.ok) {
    writeJsonError(`Failed to fetch job details from ${targetUrl} (HTTP ${res.status})`, "FETCH_ERROR");
  }

  const html = await res.text();

  // Extract JobPosting metadata using resilient regex (handles unescaped newlines in JSON strings)
  let title = "Unknown Title";
  let company = "Unknown Company";
  let datePosted: string | null = null;
  let description = "";

  const titleM = html.match(/"title"\s*:\s*"([\s\S]*?)",/);
  if (titleM) {
    title = stripHtml(titleM[1].replace(/[\r\n\t]+/g, " ").replace(/\|\s*Relocation Offered.*/i, "")).trim();
  }

  const orgM = html.match(/"hiringOrganization"\s*:\s*\{[\s\S]*?"name"\s*:\s*"([^"]+)"/);
  if (orgM) {
    company = stripHtml(orgM[1]).trim();
  }

  const dateMatch = html.match(/"datePosted"\s*:\s*"([^"]+)"/);
  if (dateMatch) {
    datePosted = parseDate(dateMatch[1]);
  }

  const descM = html.match(/"description"\s*:\s*"([\s\S]*?)"\s*,\s*"identifier"/);
  if (descM) {
    description = stripHtml(descM[1]);
  }

  // Location
  const locMatch = html.match(/<title>[\s\S]*?in\s+([^🇯🇵\n<]+)/);
  const location = locMatch ? stripHtml(locMatch[1]).trim() : "International (Relocation)";

  // Direct Apply Button
  const applyMatch = html.match(/<a\s+href="([^"]+)"[^>]*class="[^"]*apply-button/);
  const directApplyUrl = applyMatch && applyMatch[1].startsWith("http") ? applyMatch[1] : null;

  // Relocation Package Items
  const packageMatches = [
    ...html.matchAll(/<div class="relocation-packages__item[^"]*">[\s\S]*?<img[^>]*alt="([^"]+)"/g)
  ];
  const relocationPerks = packageMatches.map((m) => stripHtml(m[1])).filter(Boolean);

  const format = options.format || "plain";

  if (format === "json") {
    console.log(
      JSON.stringify(
        {
          id: idOrUrl,
          title,
          company,
          location,
          datePosted,
          url: targetUrl,
          directApplyUrl,
          relocationPerks,
          description: description || null
        },
        null,
        2
      )
    );
    return;
  }

  console.log(`\n============================================================`);
  console.log(`[${company}] ${title}`);
  console.log(`Location: ${location}`);
  if (datePosted) console.log(`Posted:   ${datePosted}`);
  console.log(`Relocate.me URL: ${targetUrl}`);
  if (directApplyUrl) console.log(`Direct Apply:    ${directApplyUrl}`);
  if (relocationPerks.length > 0) {
    console.log(`Relocation Perks: ${relocationPerks.join(", ")}`);
  }
  console.log(`============================================================\n`);
  if (description) {
    console.log(`Description:\n${description.slice(0, 2000)}...\n`);
  }
}
