export interface JobResult {
  id: string;
  title: string;
  company: string;
  location: string;
  date: string | null;
  url: string;
  workMode: string | null;
  snippet?: string;
}

export interface JobDetail extends JobResult {
  description: string;
  deadline: string | null;
  department: string | null;
  atsJobId: string | null;
}

const BASE_URL = "https://jobs.ascendion.com";
const DOMAIN = "ascendion.com";

export function writeError(code: string, message: string): never {
  process.stderr.write(JSON.stringify({ error: message, code }) + "\n");
  process.exit(1);
}

export function cleanHtml(raw: string): string {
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
    .trim();
}

export function epochToIso(ts: number | null | undefined): string | null {
  if (!ts) return null;
  // Eightfold uses seconds since epoch
  const d = new Date(ts * 1000);
  if (isNaN(d.getTime())) return null;
  return d.toISOString().slice(0, 10);
}

import https from "node:https";

export async function fetchJson(
  url: string,
  retries = 3
): Promise<any> {
  let attempt = 0;
  while (attempt < retries) {
    try {
      const result = await new Promise<any>((resolve, reject) => {
        const req = https.get(
          url,
          {
            headers: {
              "User-Agent": "Mozilla/5.0 (compatible; ascendion-search-cli/1.0)",
              Accept: "application/json",
            },
          },
          (res) => {
            if (res.statusCode && res.statusCode >= 300 && res.statusCode < 400 && res.headers.location) {
              return fetchJson(res.headers.location, retries).then(resolve).catch(reject);
            }

            let data = "";
            res.on("data", (chunk) => (data += chunk));
            res.on("end", () => {
              if (res.statusCode && res.statusCode >= 400) {
                reject(new Error(`HTTP ${res.statusCode}: ${data.slice(0, 200)}`));
                return;
              }
              try {
                resolve(JSON.parse(data));
              } catch {
                reject(new Error(`Invalid JSON from ${url}: ${data.slice(0, 200)}`));
              }
            });
          }
        );
        req.on("error", reject);
      });

      return result;
    } catch (err: any) {
      attempt++;
      if (attempt >= retries) {
        writeError("FETCH_FAILED", `Failed to fetch ${url}: ${err?.message || err}`);
      }
      await new Promise((r) => setTimeout(r, 1000 * attempt));
    }
  }
  return null;
}

export interface SearchApiParams {
  query?: string;
  location?: string;
  workMode?: string;
  start?: number;
  limit?: number;
}

export function buildSearchUrl(params: SearchApiParams): string {
  const qs = new URLSearchParams();
  qs.set("domain", DOMAIN);
  qs.set("start", String(params.start ?? 0));
  qs.set("limit", String(params.limit ?? 20));

  if (params.query) qs.set("query", params.query);
  if (params.location) qs.set("location", params.location);
  if (params.workMode) qs.set("work_location_option", params.workMode);

  return `${BASE_URL}/api/pcsx/search?${qs.toString()}`;
}

export function buildDetailUrl(positionId: string): string {
  const qs = new URLSearchParams();
  qs.set("domain", DOMAIN);
  qs.set("position_id", positionId);
  return `${BASE_URL}/api/pcsx/position_details?${qs.toString()}`;
}

export function positionToJobResult(pos: any): JobResult {
  const locations = (pos.locations || []).join(", ") || "Unknown";
  return {
    id: String(pos.id),
    title: pos.name || "Untitled",
    company: "Ascendion",
    location: locations,
    date: epochToIso(pos.postedTs),
    url: `${BASE_URL}${pos.positionUrl || `/careers/job/${pos.id}`}`,
    workMode: pos.workLocationOption || null,
    snippet: pos.displayJobId ? `Job ID: ${pos.displayJobId}` : undefined,
  };
}

export function positionToJobDetail(pos: any): JobDetail {
  const base = positionToJobResult(pos);
  return {
    ...base,
    description: pos.jobDescription ? cleanHtml(pos.jobDescription) : "No description available.",
    deadline: null,
    department: pos.department || null,
    atsJobId: pos.atsJobId || pos.displayJobId || null,
  };
}

export function parsePositionId(idOrUrl: string): string {
  // Full URL: https://jobs.ascendion.com/careers/job/1970324837507063
  const urlMatch = idOrUrl.match(/\/careers\/job\/(\d+)/);
  if (urlMatch) return urlMatch[1];

  // Just a numeric ID
  if (/^\d+$/.test(idOrUrl.trim())) return idOrUrl.trim();

  writeError("INVALID_ARGUMENT", `Cannot parse position ID from: ${idOrUrl}. Expected numeric ID or jobs.ascendion.com URL.`);
}
