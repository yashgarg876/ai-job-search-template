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
}

export const TARGET_COMPANIES = ["paypay", "mercari", "smartnews", "caddi", "rakuten"] as const;
export type TargetCompany = (typeof TARGET_COMPANIES)[number];

const USER_AGENT = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36";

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

export async function fetchWithTimeout(url: string, options: RequestInit = {}, timeoutMs = 12000): Promise<Response> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);

  try {
    const res = await fetch(url, {
      ...options,
      signal: controller.signal,
      headers: {
        "User-Agent": USER_AGENT,
        ...(options.headers || {})
      }
    });
    return res;
  } finally {
    clearTimeout(timer);
  }
}

// 1. PayPay (Greenhouse)
export async function fetchPayPayJobs(): Promise<StandardJobCard[]> {
  try {
    const res = await fetchWithTimeout("https://boards-api.greenhouse.io/v1/boards/paypay/jobs?content=true");
    if (!res.ok) return [];
    const data = (await res.json()) as { jobs?: any[] };
    const rawJobs = data.jobs || [];

    return rawJobs.map((j) => ({
      id: `paypay/${j.id}`,
      title: (j.title || "").trim(),
      company: "PayPay",
      location: j.location?.name?.trim() || "Tokyo, Japan",
      date: parseDate(j.updated_at),
      deadline: null,
      url: j.absolute_url || `https://job-boards.greenhouse.io/paypay/jobs/${j.id}`,
      description: j.content ? stripHtml(j.content).slice(0, 1000) : null,
      tags: ["Visa Sponsorship", "Japan Tech", "Relocation Support"]
    }));
  } catch {
    return [];
  }
}

// 2, 3, 4. Workable Accounts: Mercari, SmartNews, CADDi
export async function fetchWorkableJobs(
  account: "mercari" | "smartnews" | "caddi",
  displayName: string,
  query = ""
): Promise<StandardJobCard[]> {
  try {
    const url = `https://apply.workable.com/api/v3/accounts/${encodeURIComponent(account)}/jobs`;
    let token: string | null = null;
    const allRawJobs: any[] = [];
    let pages = 0;
    const maxPages = query ? 3 : 5; // Fetch up to 30-50 jobs

    do {
      pages++;
      const body: Record<string, any> = {};
      if (query) body.query = query;
      if (token) body.token = token;

      const res = await fetchWithTimeout(url, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body)
      });
      if (!res.ok) break;

      const data = (await res.json()) as { results?: any[]; nextPage?: string | null };
      const rawJobs = data.results || [];
      allRawJobs.push(...rawJobs);

      token = data.nextPage || null;
      if (!token || rawJobs.length === 0) break;
    } while (pages < maxPages);

    return allRawJobs.map((j) => {
      const locParts = [j.location?.city, j.location?.region, j.location?.country].filter(Boolean);
      const loc = locParts.length > 0 ? locParts.join(", ") : "Tokyo, Japan";
      const shortcode = j.shortcode || String(j.id);
      return {
        id: `${account}/${shortcode}`,
        title: (j.title || "").trim(),
        company: displayName,
        location: loc,
        date: parseDate(j.published),
        deadline: null,
        url: `https://apply.workable.com/${account}/j/${shortcode}/`,
        description: j.description ? stripHtml(j.description).slice(0, 1000) : null,
        tags: ["Visa Sponsorship", "Japan Tech", "Relocation Support"]
      };
    });
  } catch {
    return [];
  }
}

// 5. Rakuten (Radancy / Phenom Search Portal)
export async function fetchRakutenJobs(query = ""): Promise<StandardJobCard[]> {
  try {
    const cleanQuery = query.trim();
    const url = cleanQuery
      ? `https://japan-job-en.rakuten.careers/search-jobs/${encodeURIComponent(cleanQuery)}`
      : "https://japan-job-en.rakuten.careers/search-jobs";

    const res = await fetchWithTimeout(url, {
      headers: { Accept: "text/html" }
    });
    if (!res.ok) return [];

    const html = await res.text();
    const jobPattern = /<a\s+href="(\/job\/[^"]+)"\s+data-job-id="([^"]+)">\s*<h2>([\s\S]*?)<\/h2>[\s\S]*?<span class="job-location">Location:\s*([^<]*)<\/span>[\s\S]*?(?:<span class="job-category">Category:\s*([^<]*)<\/span>)?/gi;

    const cards: StandardJobCard[] = [];
    let match: RegExpExecArray | null;

    while ((match = jobPattern.exec(html)) !== null) {
      const href = match[1];
      const jobId = match[2];
      const rawTitle = match[3];
      const rawLoc = match[4];
      const rawCat = match[5];

      const title = stripHtml(rawTitle);
      const location = stripHtml(rawLoc) || "Tokyo, Japan";
      const category = rawCat ? stripHtml(rawCat) : null;

      const tags = ["Visa Sponsorship", "Japan Tech", "Relocation Support"];
      if (category) tags.push(category);

      cards.push({
        id: `rakuten/${jobId}`,
        title,
        company: "Rakuten",
        location,
        date: null,
        deadline: null,
        url: `https://japan-job-en.rakuten.careers${href}`,
        description: category ? `Category: ${category} at Rakuten Group.` : null,
        tags
      });
    }

    return cards;
  } catch {
    return [];
  }
}

export async function enrichRakutenDate(card: StandardJobCard): Promise<void> {
  if (card.date || !card.url.includes("rakuten.careers")) return;
  try {
    const detailRes = await fetchWithTimeout(card.url, {}, 5000);
    if (detailRes.ok) {
      const pageText = await detailRes.text();
      const dateMatch = pageText.match(/"datePosted"\s*:\s*"([^"]+)"/);
      if (dateMatch) {
        card.date = parseDate(dateMatch[1]);
      }
    }
  } catch {
    // Ignore network error during date enrichment
  }
}
