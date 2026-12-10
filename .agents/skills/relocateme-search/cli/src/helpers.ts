export interface StandardJobCard {
  id: string;
  title: string;
  company: string;
  location: string;
  date: string | null;
  deadline: string | null;
  url: string;
  description: string | null;
  salary?: string | null;
  tags?: string[];
  applyUrl?: string | null;
}

const USER_AGENT =
  "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36";

export function writeJsonError(error: string, code: string, status = 1): never {
  console.error(JSON.stringify({ error, code }));
  process.exit(status);
}

export function stripHtml(html: string): string {
  if (!html) return "";
  return html
    .replace(/<style[^>]*>[\s\S]*?<\/style>/gi, "")
    .replace(/<script[^>]*>[\s\S]*?<\/script>/gi, "")
    .replace(/<[^>]+>/g, " ")
    .replace(/&amp;/g, "&")
    .replace(/&lt;/g, "<")
    .replace(/&gt;/g, ">")
    .replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'")
    .replace(/&nbsp;/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

export function parseDate(dateStr?: string | null): string | null {
  if (!dateStr) return null;
  const d = new Date(dateStr);
  if (isNaN(d.getTime())) return null;
  return d.toISOString().split("T")[0];
}

export async function fetchWithTimeout(
  url: string,
  options: RequestInit = {},
  timeoutMs = 12000
): Promise<Response> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);

  try {
    const res = await fetch(url, {
      ...options,
      signal: controller.signal,
      headers: {
        "User-Agent": USER_AGENT,
        Accept: "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        ...(options.headers || {})
      }
    });
    return res;
  } finally {
    clearTimeout(timer);
  }
}

export function parseJobCardsFromHtml(html: string): StandardJobCard[] {
  const jobBlocks = html.split(/<div class="jobs-list__job([^"]*)">/).slice(1);
  const jobs: StandardJobCard[] = [];

  for (let i = 0; i < jobBlocks.length; i += 2) {
    const extraClass = jobBlocks[i] || "";
    const block = jobBlocks[i + 1] || "";
    if (extraClass.includes("job_featured")) continue;

    const titleMatch = block.match(
      /<div class="job__title">\s*<a href="([^"]+)">\s*<b>([\s\S]*?)<\/b>(?:\s*in\s*([^<]*))?<\/a>/
    );
    if (!titleMatch) continue;

    const href = titleMatch[1];
    const title = stripHtml(titleMatch[2]);
    const rawCity = titleMatch[3] ? stripHtml(titleMatch[3]) : "";

    const companyMatches = [
      ...block.matchAll(/<div class="job__company text4-medium">[\s\S]*?<p>([^<]+)<\/p>/g)
    ];
    const country = companyMatches[0]?.[1] ? stripHtml(companyMatches[0][1]) : "";
    const company = companyMatches[1]?.[1] ? stripHtml(companyMatches[1][1]) : "Unknown";

    const previewMatch = block.match(/<p class="job__preview">([\s\S]*?)<\/p>/);
    const preview = previewMatch ? stripHtml(previewMatch[1]) : null;

    const cleanHref = href.startsWith("/") ? href.slice(1) : href;
    const parts = cleanHref.split("/");
    const idSlug = parts.length >= 2 ? `${parts[parts.length - 2]}/${parts[parts.length - 1]}` : cleanHref;

    const locParts = [rawCity, country].filter(Boolean);
    const location = locParts.length > 0 ? locParts.join(", ") : "International (Relocation)";

    jobs.push({
      id: idSlug,
      title,
      company,
      location,
      date: null,
      deadline: null,
      url: `https://relocate.me/${cleanHref}`,
      description: preview,
      tags: ["Relocation Support", "Visa Sponsorship", country].filter(Boolean) as string[]
    });
  }

  return jobs;
}

export async function enrichJobDate(card: StandardJobCard): Promise<void> {
  if (card.date) return;
  try {
    const res = await fetchWithTimeout(card.url, {}, 6000);
    if (!res.ok) return;
    const html = await res.text();
    const dateMatch = html.match(/"datePosted"\s*:\s*"([^"]+)"/);
    if (dateMatch) {
      card.date = parseDate(dateMatch[1]);
    }
    const applyMatch = html.match(/<a\s+href="([^"]+)"[^>]*class="[^"]*apply-button/);
    if (applyMatch && applyMatch[1].startsWith("http")) {
      card.applyUrl = applyMatch[1];
    }
  } catch {
    // Ignore detail fetch errors during enrichment
  }
}
