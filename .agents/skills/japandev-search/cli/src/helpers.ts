const USER_AGENT = "Mozilla/5.0 (compatible; japandev-cli/1.0)";

export interface JobResult {
  id: string;
  title: string;
  company: string;
  location: string;
  date: string | null;
  url: string;
  salary?: string | null;
  tags?: string[];
}

export interface JobDetail extends JobResult {
  description: string;
  deadline: string | null;
  employmentType?: string | null;
}

export function writeError(code: string, message: string): never {
  process.stderr.write(JSON.stringify({ error: message, code }) + "\n");
  process.exit(1);
}

export async function fetchWithRetry(url: string, retries = 3): Promise<string> {
  let attempt = 0;
  while (attempt < retries) {
    try {
      const resp = await fetch(url, {
        headers: {
          "User-Agent": USER_AGENT,
          "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"
        }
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

export function parseJobCards(html: string): JobResult[] {
  const results: JobResult[] = [];
  const cardRegex = /<div class="job-item__inner">(.*?)(?=<div class="job-item__inner"|$)/gs;
  let cardMatch: RegExpExecArray | null;

  while ((cardMatch = cardRegex.exec(html)) !== null) {
    const cardHtml = cardMatch[1];

    const titleMatch = /class="job-item__title"[^>]*>([^<]+)<\/a>/.exec(cardHtml);
    if (!titleMatch) continue;

    const rawTitle = titleMatch[1].trim();
    const title = rawTitle
      .replace(/&amp;/g, "&")
      .replace(/&lt;/g, "<")
      .replace(/&gt;/g, ">")
      .replace(/&quot;/g, '"')
      .replace(/&#39;/g, "'")
      .replace(/\s+/g, " ");

    const urlMatch = /href="(\/jobs\/[^"]+)"/.exec(cardHtml);
    if (!urlMatch) continue;
    const path = urlMatch[1];
    const fullUrl = `https://japan-dev.com${path}`;

    const id = path.replace(/^\/jobs\//, "").replace(/\/$/, "");

    const compMatch = /alt="([^"]+)"/.exec(cardHtml);
    let company = "Japan Dev Partner";
    if (compMatch) {
      company = compMatch[1].trim();
    } else {
      const parts = id.split("/");
      if (parts.length > 0) {
        company = parts[0];
      }
    }

    const salMatch = /¥[0-9.,]+[MmkK]?\s*[-~]\s*¥?[0-9.,]+[MmkK]?/.exec(cardHtml);
    let salary: string | null = null;
    if (salMatch) {
      salary = salMatch[0].replace(/\s+/g, " ").trim();
    }

    const tags: string[] = [];
    const tagMatches = cardHtml.matchAll(/<span[^>]*>([^<]+)<\/span>/g);
    for (const tm of tagMatches) {
      const t = tm[1].trim();
      if (t && !t.startsWith("¥") && !tags.includes(t)) {
        tags.push(t);
      }
    }

    let location = "Tokyo, Japan";
    if (tags.some((t) => t.toLowerCase().includes("remote"))) {
      location = "Remote / Japan";
    }

    results.push({
      id,
      title,
      company,
      location,
      date: null,
      url: fullUrl,
      salary,
      tags
    });
  }

  return results;
}

export function parseDetail(html: string, url: string, id: string): JobDetail {
  const jsonLdRegex = /<script type="application\/ld\+json">(.*?)<\/script>/gs;
  let jsonMatch: RegExpExecArray | null;

  let title = "";
  let company = "";
  let datePosted: string | null = null;
  let deadline: string | null = null;
  let description = "";
  let employmentType: string | null = null;

  while ((jsonMatch = jsonLdRegex.exec(html)) !== null) {
    try {
      const parsed = JSON.parse(jsonMatch[1]);
      if (parsed["@type"] === "JobPosting") {
        title = parsed.title || title;
        company = parsed.hiringOrganization?.name || company;
        datePosted = parsed.datePosted ? parsed.datePosted.slice(0, 10) : null;
        deadline = parsed.validThrough ? parsed.validThrough.slice(0, 10) : null;
        description = parsed.description || description;
        employmentType = parsed.employmentType || employmentType;
        break;
      }
    } catch {
      // continue
    }
  }

  if (description) {
    description = description
      .replace(/<br\s*\/?>/gi, "\n")
      .replace(/<\/p>/gi, "\n\n")
      .replace(/<li[^>]*>/gi, "\n- ")
      .replace(/<[^>]+>/g, "")
      .replace(/&amp;/g, "&")
      .replace(/&lt;/g, "<")
      .replace(/&gt;/g, ">")
      .replace(/&quot;/g, '"')
      .replace(/&#39;/g, "'")
      .trim();
  }

  return {
    id,
    title: title || "Job Posting",
    company: company || "Japan Dev Partner",
    location: "Tokyo, Japan",
    date: datePosted,
    deadline,
    url,
    description: description || "No detailed description available.",
    employmentType
  };
}
