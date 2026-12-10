export interface GreenhouseJobSummary {
  id: number | string;
  title: string;
  absolute_url: string;
  location: { name: string } | null;
  updated_at: string;
  requisition_id?: string;
  departments?: Array<{ id: number; name: string }>;
  offices?: Array<{ id: number; name: string; location?: string }>;
  content?: string;
}

export interface StandardJobCard {
  id: string;
  title: string;
  company: string;
  location: string;
  date: string | null;
  deadline: string | null;
  url: string;
  description: string | null;
}

export const CURATED_TECH_BOARDS: string[] = [
  "stripe",
  "figma",
  "airbnb",
  "cloudflare",
  "datadog",
  "canva",
  "brex",
  "ramp",
  "affirm",
  "coinbase",
  "plaid",
  "instacart",
  "elastic",
  "hashicorp",
  "gitlab",
  "pinterest",
  "doordash",
  "scaleai",
  "gusto",
  "samsara",
  "mongodb",
  "remote",
  "carta",
  "automattic",
  "paypay",
  // EU Greenhouse Job Boards (job-boards.eu.greenhouse.io & European Tech Hubs)
  "fxpro",
  "cognite",
  "agilerobotsse",
  "arxroboticsgmbh",
  "navvis",
  "prolific",
  "decathlontechnology",
  "saasgroup",
  "traderepublicbank",
  "monzo",
  "wolt",
  "sumup",
  "n26",
  "getyourguide",
  "hellofresh",
  "contentful",
  "mirakl",
  "algolia",
  "doctolib",
  "truecaller",
  "moonfare"
];

export function writeJsonError(error: string, code: string, status = 1): never {
  console.error(JSON.stringify({ error, code }));
  process.exit(status);
}

export function parseGreenhouseJobUrl(input: string): { board: string; id: string } | null {
  const trimmed = input.trim();

  // Pattern 1: https://job-boards.greenhouse.io/<board>/jobs/<id>
  // Pattern 2: https://job-boards.eu.greenhouse.io/<board>/jobs/<id>
  // Pattern 3: https://boards.greenhouse.io/<board>/jobs/<id>
  const fullUrlMatch = trimmed.match(
    /^(?:https?:\/\/)?(?:job-boards|boards)(?:\.eu)?\.greenhouse\.io\/([^/?#]+)\/jobs\/([0-9]+)/i
  );
  if (fullUrlMatch) {
    return { board: fullUrlMatch[1].toLowerCase(), id: fullUrlMatch[2] };
  }

  // Pattern 3: boards.greenhouse.io/embed/job_app?for=<board>&token=<id>
  const embedMatch = trimmed.match(
    /[?&]for=([^&]+).*?[?&]token=([0-9]+)/i
  );
  if (embedMatch) {
    return { board: embedMatch[1].toLowerCase(), id: embedMatch[2] };
  }

  // Pattern 4: <board>/jobs/<id> or <board>/<id>
  const shortMatch = trimmed.match(/^([a-zA-Z0-9_-]+)\/(?:jobs\/)?([0-9]+)$/);
  if (shortMatch) {
    return { board: shortMatch[1].toLowerCase(), id: shortMatch[2] };
  }

  return null;
}

export function stripHtml(html: string): string {
  if (!html) return "";
  let text = html
    .replace(/<style[^>]*>[\s\S]*?<\/style>/gi, "")
    .replace(/<script[^>]*>[\s\S]*?<\/script>/gi, "")
    .replace(/<[^>]+>/g, " ")
    .replace(/&nbsp;/g, " ")
    .replace(/&amp;/g, "&")
    .replace(/&lt;/g, "<")
    .replace(/&gt;/g, ">")
    .replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'")
    .replace(/&#x27;/g, "'")
    .replace(/\s+/g, " ")
    .trim();
  return text;
}

export function parseDate(isoStr?: string | null): string | null {
  if (!isoStr) return null;
  try {
    const d = new Date(isoStr);
    if (isNaN(d.getTime())) return null;
    return d.toISOString().split("T")[0];
  } catch {
    return null;
  }
}

export async function fetchWithRetry(url: string, init?: RequestInit, retries = 3): Promise<Response> {
  const ua = "Mozilla/5.0 (compatible; greenhouse-cli/1.0)";
  const headers = {
    "User-Agent": ua,
    "Accept": "application/json",
    ...(init?.headers || {})
  };

  let delay = 1000;
  for (let attempt = 0; attempt <= retries; attempt++) {
    try {
      const res = await fetch(url, { ...init, headers });
      if (res.status === 429 || (res.status >= 500 && res.status <= 599)) {
        if (attempt < retries) {
          await new Promise((r) => setTimeout(r, delay));
          delay *= 2;
          continue;
        }
      }
      return res;
    } catch (err) {
      if (attempt < retries) {
        await new Promise((r) => setTimeout(r, delay));
        delay *= 2;
        continue;
      }
      throw err;
    }
  }
  throw new Error(`Failed to fetch ${url} after ${retries} retries`);
}
