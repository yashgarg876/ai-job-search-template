export interface JobResult {
  id: string;
  title: string;
  company: string;
  location: string;
  date: string | null;
  url: string;
  workMode: string | null;
  snippet?: string;
  description?: string;
}

export interface JobDetail extends JobResult {
  description: string;
  basicQualifications: string | null;
  preferredQualifications: string | null;
  jobCategory: string | null;
  jobScheduleType: string | null;
}

export const BASE_URL = "https://www.amazon.jobs";

export function writeError(code: string, message: string): never {
  process.stderr.write(JSON.stringify({ error: message, code }) + "\n");
  process.exit(1);
}

export function cleanHtml(raw: string): string {
  if (!raw) return "";
  return raw
    .replace(/<br\s*\/?>/gi, "\n")
    .replace(/<\/p>/gi, "\n\n")
    .replace(/<\/div>/gi, "\n")
    .replace(/<li[^>]*>/gi, "\n- ")
    .replace(/<[^>]+>/g, " ")
    .replace(/&amp;/g, "&")
    .replace(/&lt;/g, "<")
    .replace(/&gt;/g, ">")
    .replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'")
    .replace(/&#x27;/g, "'")
    .replace(/\\"/g, '"')
    .replace(/\n\s*\n\s*\n/g, "\n\n")
    .replace(/[ \t]+/g, " ")
    .replace(/(?:\s*null)+$/gi, "")
    .trim();
}

export function extractAmazonJobId(idOrUrl: string): string {
  const match = idOrUrl.match(/(?:jobs\/|id=)(\d+)/);
  if (match) return match[1];
  const digits = idOrUrl.replace(/\D/g, "");
  if (digits.length >= 5) return digits;
  return idOrUrl.trim();
}

export function parseAmazonDate(dateStr: string | null | undefined): string | null {
  if (!dateStr) return null;
  const d = new Date(dateStr);
  if (isNaN(d.getTime())) return null;
  const year = d.getFullYear();
  const month = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

export const COUNTRY_CODES: Record<string, string> = {
  india: "IND",
  japan: "JPN",
  germany: "DEU",
  uk: "GBR",
  "united kingdom": "GBR",
  ireland: "IRL",
  poland: "POL",
  netherlands: "NLD",
  singapore: "SGP",
  australia: "AUS",
  canada: "CAN",
  usa: "USA",
  "united states": "USA",
  spain: "ESP",
  france: "FRA",
  italy: "ITA",
  luxembourg: "LUX",
};

export function buildSearchUrl(options: {
  query?: string;
  location?: string;
  offset?: number;
  limit?: number;
}): string {
  const url = new URL(`${BASE_URL}/en/search.json`);
  url.searchParams.set("sort", "recent");

  if (options.query) {
    url.searchParams.set("base_query", options.query);
  }

  if (options.location) {
    const locLower = options.location.toLowerCase().trim();
    if (locLower === "remote" || locLower === "virtual") {
      url.searchParams.set("is_virtual", "1");
    } else if (COUNTRY_CODES[locLower]) {
      url.searchParams.set("country", COUNTRY_CODES[locLower]);
    } else {
      url.searchParams.set("loc_query", options.location);
    }
  }

  url.searchParams.set("result_limit", String(options.limit || 20));
  if (options.offset) {
    url.searchParams.set("offset", String(options.offset));
  }

  return url.toString();
}

export function amazonJobToResult(j: any): JobResult {
  const id = String(j.id_icims || j.id || "");
  const title = (j.title || "Unknown Title").trim();
  const company = "Amazon";
  const location = (j.normalized_location || j.location || "Unspecified").trim();
  const date = parseAmazonDate(j.posted_date);
  const jobPath = j.job_path ? j.job_path.replace(/^\/+/, "") : `en/jobs/${id}`;
  const url = `${BASE_URL}/${jobPath}`;
  const workMode = j.is_virtual === 1 || j.is_virtual === "1" ? "remote" : (j.job_schedule_type || "onsite");

  const fullDesc = [
    cleanHtml(j.description || ""),
    j.basic_qualifications ? `\n\nBasic Qualifications:\n${cleanHtml(j.basic_qualifications)}` : "",
    j.preferred_qualifications ? `\n\nPreferred Qualifications:\n${cleanHtml(j.preferred_qualifications)}` : "",
  ].join("").trim();

  const snippet = cleanHtml(j.description_short || j.basic_qualifications || j.description || "").slice(0, 200);

  return {
    id,
    title,
    company,
    location,
    date,
    url,
    workMode,
    snippet,
    description: fullDesc,
  };
}

export async function fetchJson(url: string, timeoutMs: number = 15000): Promise<any> {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), timeoutMs);

  try {
    const res = await fetch(url, {
      headers: {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        Accept: "application/json, text/plain, */*",
        "Accept-Language": "en-US,en;q=0.9",
      },
      signal: controller.signal,
    });

    if (!res.ok) {
      writeError("HTTP_ERROR", `Amazon Jobs request failed with status ${res.status}: ${res.statusText}`);
    }

    return await res.json();
  } catch (err: any) {
    if (err.name === "AbortError") {
      writeError("TIMEOUT", `Amazon Jobs request timed out after ${timeoutMs}ms`);
    }
    writeError("NETWORK_ERROR", `Failed to fetch from Amazon Jobs: ${err.message || String(err)}`);
  } finally {
    clearTimeout(timeout);
  }
}
