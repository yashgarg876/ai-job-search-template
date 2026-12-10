export interface JobResult {
  id: string;
  title: string;
  company: string;
  location: string;
  date: string | null;
  url: string;
  snippet?: string;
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

export function normalizeDate(rawDate?: string | null): string | null {
  if (!rawDate) return null;
  const trimmed = rawDate.trim();
  // Formats like DD/MM/YYYY
  const dmy = trimmed.match(/^(\d{1,2})\/(\d{1,2})\/(\d{4})$/);
  if (dmy) {
    const day = dmy[1].padStart(2, "0");
    const month = dmy[2].padStart(2, "0");
    const year = dmy[3];
    return `${year}-${month}-${day}`;
  }
  // If ISO YYYY-MM-DD
  const iso = trimmed.match(/^(\d{4}-\d{2}-\d{2})/);
  if (iso) {
    return iso[1];
  }
  return trimmed;
}

export function cleanHtml(raw: string): string {
  return raw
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
    .replace(/\s+/g, " ")
    .trim();
}

import http from "node:http";
import https from "node:https";

export async function fetchUrl(
  url: string,
  cookie = "",
  retries = 3
): Promise<{ status: number; text: string; cookie: string }> {
  let attempt = 0;
  while (attempt < retries) {
    try {
      const res = await new Promise<{ status: number; text: string; cookie: string }>((resolve, reject) => {
        const isHttps = url.startsWith("https:");
        const client = isHttps ? https : http;
        const agent = isHttps ? new https.Agent({ rejectUnauthorized: false }) : undefined;

        const req = client.get(
          url,
          {
            agent,
            headers: {
              "User-Agent": "curl/8.7.1",
              "Accept": "*/*",
              ...(cookie ? { Cookie: cookie } : {})
            }
          },
          (r) => {
            const setCookies = (r.headers["set-cookie"] || []).map((c) => c.split(";")[0]);
            const currentCookies = cookie ? cookie.split("; ") : [];
            const mergedCookies = [...new Set([...currentCookies, ...setCookies])].join("; ");

            if (r.statusCode && r.statusCode >= 300 && r.statusCode < 400 && r.headers.location) {
              const redirectUrl = new URL(r.headers.location, url).toString();
              return fetchUrl(redirectUrl, mergedCookies, retries).then(resolve).catch(reject);
            }

            let data = "";
            r.on("data", (chunk) => (data += chunk));
            r.on("end", () => {
              resolve({
                status: r.statusCode || 0,
                text: data,
                cookie: mergedCookies
              });
            });
          }
        );
        req.on("error", reject);
      });

      return res;
    } catch (err: any) {
      attempt++;
      if (attempt >= retries) {
        writeError("FETCH_FAILED", `Failed to fetch ${url}: ${err?.message || err}`);
      }
      await new Promise((r) => setTimeout(r, 1000 * attempt));
    }
  }
  return { status: 0, text: "", cookie: "" };
}

export function parseJobCards(html: string): JobResult[] {
  const results: JobResult[] = [];
  const itemRegex = /<li class="infinitescroll-item">([\s\S]*?)<\/li>/g;
  let match: RegExpExecArray | null;

  while ((match = itemRegex.exec(html)) !== null) {
    const cardHtml = match[1];

    const titleMatch = cardHtml.match(/<span class="span10 job-name"[^>]*>([\s\S]*?)<\/span>/i);
    const title = titleMatch ? cleanHtml(titleMatch[1]) : "";
    if (!title) continue;

    const linkMatch = cardHtml.match(/<a href="(\/job\/[^"?]+)/i);
    const path = linkMatch ? linkMatch[1] : "";
    if (!path) continue;

    const url = `https://jobs.en-jp.teksystems.com${path}`;
    const idMatch = path.match(/\/([a-f0-9-]+)$/i);
    const id = idMatch ? idMatch[1] : path.replace("/job/", "");

    const locMatch = cardHtml.match(/<strong class="local">Location:\s*<\/strong>\s*([^<]+)/i);
    const location = locMatch ? cleanHtml(locMatch[1]) : "Tokyo, Japan";

    const dateMatch = cardHtml.match(/<strong class="local"\s*>Date Posted:\s*<\/strong>\s*([0-9/]+)/i);
    const rawDate = dateMatch ? dateMatch[1].trim() : null;
    const date = normalizeDate(rawDate);

    const descMatch = cardHtml.match(/<div class="custom-vspace"><\/div>\s*<div>([\s\S]*?)<\/div>/i);
    const snippet = descMatch ? cleanHtml(descMatch[1]) : undefined;

    results.push({
      id,
      title,
      company: "TEKsystems Japan",
      location,
      date,
      url,
      snippet
    });
  }

  return results;
}

export function parseDetail(html: string, url: string, id: string): JobDetail {
  const jsonLdMatch = html.match(/<script type="application\/ld\+json">([\s\S]*?)<\/script>/i);
  let title = "";
  let company = "TEKsystems Japan";
  let datePosted: string | null = null;
  let deadline: string | null = null;
  let description = "";
  let employmentType: string | null = null;
  let location = "Tokyo, Japan";

  if (jsonLdMatch) {
    try {
      const parsed = JSON.parse(jsonLdMatch[1]);
      title = parsed.title || title;
      if (parsed.hiringOrganization?.name) {
        company = parsed.hiringOrganization.name;
      }
      if (parsed.datePosted) {
        datePosted = normalizeDate(parsed.datePosted);
      }
      if (parsed.validThrough) {
        deadline = normalizeDate(parsed.validThrough);
      }
      if (parsed.employmentType) {
        employmentType = parsed.employmentType;
      }
      if (parsed.description) {
        description = cleanHtml(parsed.description);
      }
      if (parsed.jobLocation?.address?.addressLocality) {
        location = `${parsed.jobLocation.address.addressLocality}, Japan`;
      }
    } catch {
      // fallback to HTML regex below
    }
  }

  if (!title) {
    const t = html.match(/<title>([^<]+)<\/title>/i);
    title = t ? cleanHtml(t[1].split("|")[0]) : "Job Posting";
  }

  if (!description) {
    const bodyMatch = html.match(/<div class="job-description"[^>]*>([\s\S]*?)<\/div>/i) ||
                      html.match(/<div class="custom-desc"[^>]*>([\s\S]*?)<\/div>/i);
    description = bodyMatch ? cleanHtml(bodyMatch[1]) : "No full description available.";
  }

  return {
    id,
    title,
    company,
    location,
    date: datePosted,
    deadline,
    url,
    description,
    employmentType
  };
}
