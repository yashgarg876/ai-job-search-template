export interface JobResult {
  id: string;
  title: string;
  company: string;
  location: string;
  date: string | null;
  url: string;
  salary?: string | null;
  snippet?: string;
}

export interface JobDetail extends JobResult {
  description: string;
  deadline: string | null;
  employmentType?: string | null;
}

const USER_AGENT = "Mozilla/5.0 (compatible; michaelpage-jp-cli/1.0)";

export function writeError(code: string, message: string): never {
  process.stderr.write(JSON.stringify({ error: message, code }) + "\n");
  process.exit(1);
}

export function stripInvisible(text: string): string {
  return text
    // Strip control characters, bidi markers, zero-width, tag characters
    .replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F\u007F-\u009F]/g, "")
    .replace(/[\u200B-\u200D\uFEFF]/g, "")
    .replace(/[\u202A-\u202E\u2066-\u2069]/g, "")
    .replace(/[\uE000-\uF8FF]/g, "")
    .replace(/[\u{E0000}-\u{E007F}]/gu, "");
}

export function cleanHtml(raw: string): string {
  if (!raw) return "";
  return stripInvisible(
    raw
      .replace(/<script\b[^<]*(?:(?!<\/script>)<[^<]*)*<\/script>/gi, "")
      .replace(/<style\b[^<]*(?:(?!<\/style>)<[^<]*)*<\/style>/gi, "")
      .replace(/<br\s*\/?>/gi, "\n")
      .replace(/<\/p>/gi, "\n\n")
      .replace(/<li[^>]*>/gi, "\n- ")
      .replace(/<[^>]+>/g, " ")
      .replace(/&amp;/g, "&")
      .replace(/&lt;/g, "<")
      .replace(/&gt;/g, ">")
      .replace(/&quot;/g, '"')
      .replace(/&#39;/g, "'")
      .replace(/&#x27;/g, "'")
      .replace(/&nbsp;/g, " ")
      .replace(/[ \t]+/g, " ")
      .replace(/\n\s*\n\s*\n+/g, "\n\n")
      .trim()
  );
}

export async function fetchWithRetry(
  url: string,
  retries = 3,
  extraHeaders: Record<string, string> = {}
): Promise<string> {
  let attempt = 0;
  while (attempt < retries) {
    try {
      const resp = await fetch(url, {
        headers: {
          "User-Agent": USER_AGENT,
          "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
          ...extraHeaders,
        },
      });

      if (resp.status === 404) {
        return "";
      }

      if (resp.status === 429 || resp.status >= 500) {
        attempt++;
        if (attempt >= retries) {
          writeError("RATE_LIMITED", `HTTP ${resp.status} after ${retries} attempts: ${url}`);
        }
        const delay = Math.pow(2, attempt) * 1000 + Math.random() * 500;
        await new Promise((r) => setTimeout(r, delay));
        continue;
      }

      if (!resp.ok) {
        writeError("HTTP_ERROR", `HTTP ${resp.status} fetching ${url}`);
      }

      return await resp.text();
    } catch (e: any) {
      attempt++;
      if (attempt >= retries) {
        writeError("FETCH_FAILED", `Failed to fetch ${url}: ${e?.message || e}`);
      }
      await new Promise((r) => setTimeout(r, 1000 * attempt));
    }
  }
  return "";
}

export function parseJobCards(htmlFragment: string): JobResult[] {
  const jobs: JobResult[] = [];
  const tiles = htmlFragment.match(/<div[^>]*class="[^"]*job-tile[^"]*"[\s\S]*?(?=<div[^>]*class="[^"]*job-tile[^"]*"|<\/li>|$)/gi) || [];

  for (const tile of tiles) {
    const titleMatch = tile.match(/<div[^>]*class="job-title[^"]*"[^>]*>\s*<h3><a[^>]*href="([^"]+)"[^>]*>([\s\S]*?)<\/a>/i);
    if (!titleMatch) continue;

    const rawHref = titleMatch[1];
    const rawTitle = titleMatch[2];
    const title = cleanHtml(rawTitle);
    const cleanHref = rawHref.split("?")[0].replace(/\/+$/, "");
    const url = cleanHref.startsWith("http") ? cleanHref : `https://www.michaelpage.co.jp${cleanHref}`;

    const refMatch = url.match(/\/ref\/([^/?#]+)/i);
    const id = refMatch ? refMatch[1] : `mp-${Math.abs(url.split("").reduce((a, b) => ((a << 5) - a) + b.charCodeAt(0), 0))}`;

    const locMatch = tile.match(/<div[^>]*class="job-location"[^>]*>([\s\S]*?)<\/div>/i);
    const location = locMatch ? cleanHtml(locMatch[1]) : "Japan";

    const salMatch = tile.match(/<div[^>]*class="job-salary"[^>]*>([\s\S]*?)<\/div>/i);
    const salary = salMatch ? cleanHtml(salMatch[1]) : null;

    const compTypeMatch = tile.match(/<div[^>]*class="job-company-type"[^>]*>([\s\S]*?)<\/div>/i);
    const compType = compTypeMatch ? cleanHtml(compTypeMatch[1]) : "";
    const company = compType ? `Michael Page (${compType})` : "Michael Page";

    // Approximate date from ref ID (jn-MMYYYY-XXXXXXX)
    let date: string | null = null;
    const dateRef = id.match(/^jn-(\d{2})(\d{4})-/i);
    if (dateRef) {
      const month = dateRef[1];
      const year = dateRef[2];
      date = `${year}-${month}-01`;
    }

    const sumMatch = tile.match(/<div[^>]*class="job-summary"[^>]*>([\s\S]*?)<\/div>\s*<\/div>/i);
    const bulletMatch = tile.match(/<div[^>]*class="bullet_points"[^>]*>([\s\S]*?)<\/div>\s*<\/div>/i);
    const combinedSnippet = [
      sumMatch ? cleanHtml(sumMatch[1]) : "",
      bulletMatch ? cleanHtml(bulletMatch[1]) : "",
    ].filter(Boolean).join("\n");

    jobs.push({
      id,
      title,
      company,
      location,
      date,
      url,
      salary,
      snippet: combinedSnippet,
    });
  }

  return jobs;
}

export function parseJobDetail(html: string, fallbackUrl: string, fallbackId: string): JobDetail {
  let title = "";
  let company = "Michael Page";
  let location = "Japan";
  let date: string | null = null;
  let salary: string | null = null;
  let description = "";

  // 1. Check JSON-LD
  const jsonLdMatch = html.match(/<script type="application\/ld\+json">([\s\S]*?)<\/script>/i);
  if (jsonLdMatch) {
    try {
      const parsed = JSON.parse(jsonLdMatch[1], (key, value) => {
        return typeof value === "string" ? stripInvisible(value) : value;
      });
      if (parsed) {
        if (parsed.title) title = cleanHtml(parsed.title);
        if (parsed.datePosted) date = parsed.datePosted.slice(0, 10);
        if (parsed.jobLocation?.address?.addressLocality) {
          location = cleanHtml(parsed.jobLocation.address.addressLocality);
        }
        if (parsed.baseSalary?.value?.minValue && parsed.baseSalary?.value?.maxValue) {
          const curr = parsed.baseSalary.currency || "JPY";
          salary = `${curr} ${parsed.baseSalary.value.minValue} - ${parsed.baseSalary.value.maxValue} / ${parsed.baseSalary.value.unitText || "YEAR"}`;
        }
        if (parsed.description) {
          description = cleanHtml(parsed.description);
        }
      }
    } catch {
      // Fall through to HTML scraping
    }
  }

  // 2. Fallbacks from semantic HTML
  if (!title) {
    const h1Match = html.match(/<h1[^>]*>([\s\S]*?)<\/h1>/i);
    if (h1Match) title = cleanHtml(h1Match[1]);
  }

  const clientMatch = html.match(/<div class="[^"]*job_advert__job-desc-company[^"]*"[^>]*>([\s\S]*?)<\/div>/i);
  const roleMatch = html.match(/<div class="[^"]*job_advert__job-desc-role[^"]*"[^>]*>([\s\S]*?)<\/div>/i);
  const candidateMatch = html.match(/<div class="[^"]*job_advert__job-desc-candidate[^"]*"[^>]*>([\s\S]*?)<\/div>/i);
  const dealMatch = html.match(/<div class="[^"]*job_advert__job-desc-deal[^"]*"[^>]*>([\s\S]*?)<\/div>/i);
  const highlightsMatch = html.match(/<div class="[^"]*job_advert__job-desc-bullet-points[^"]*"[^>]*>([\s\S]*?)<\/div>/i);

  const sections: string[] = [];
  if (highlightsMatch) {
    sections.push(`### Highlights\n${cleanHtml(highlightsMatch[1])}`);
  }
  if (clientMatch) {
    sections.push(`### About Our Client\n${cleanHtml(clientMatch[1])}`);
  }
  if (roleMatch) {
    sections.push(`### Job Description\n${cleanHtml(roleMatch[1])}`);
  }
  if (candidateMatch) {
    sections.push(`### Requirements & Candidate Profile\n${cleanHtml(candidateMatch[1])}`);
  }
  if (dealMatch) {
    sections.push(`### What's on Offer\n${cleanHtml(dealMatch[1])}`);
  }

  if (sections.length > 0) {
    description = sections.join("\n\n");
  }

  // ID from fallback or URL
  const refMatch = fallbackUrl.match(/\/ref\/([^/?#]+)/i);
  const id = refMatch ? refMatch[1] : fallbackId;

  return {
    id,
    title: title || "Untitled Role",
    company,
    location: location || "Japan",
    date,
    url: fallbackUrl,
    salary,
    description: description || "No description provided.",
    deadline: null,
    employmentType: "Permanent",
  };
}

