export interface AshbyJobSummary {
  id: string;
  title: string;
  department?: string;
  team?: string;
  employmentType?: string;
  location?: string;
  secondaryLocations?: Array<{ location: string }>;
  publishedAt?: string;
  isListed?: boolean;
  isRemote?: boolean;
  workplaceType?: string;
  address?: {
    postalAddress?: {
      addressRegion?: string;
      addressCountry?: string;
      addressLocality?: string;
    };
  };
  jobUrl: string;
  applyUrl: string;
  descriptionHtml?: string;
  descriptionPlain?: string;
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

export const CURATED_ASHBY_BOARDS: string[] = [
  "airapps",
  "ramp",
  "anthropic",
  "linear",
  "replit",
  "sentry",
  "deel",
  "synthesia",
  "perplexity",
  "notion",
  "cursor",
  "jasper",
  "sourcegraph",
  "mistral",
  "elevenlabs",
  "scorewarrior",
  "justplay-gmbh",
  "postman",
  "n8n",
  "pleo",
  "posthog",
  "multiverse",
  "supabase",
  "cohere",
  "railway"
];

export function writeJsonError(error: string, code: string, status = 1): never {
  console.error(JSON.stringify({ error, code }));
  process.exit(status);
}

export function parseAshbyJobUrl(input: string): { board: string; id: string } | null {
  const trimmed = input.trim();

  // Pattern 1: https://jobs.ashbyhq.com/<board>/<id> or with trailing slash/query
  const fullUrlMatch = trimmed.match(
    /^(?:https?:\/\/)?jobs\.ashbyhq\.com\/([^/?#]+)\/([a-f0-9-]+)/i
  );
  if (fullUrlMatch) {
    return { board: fullUrlMatch[1].toLowerCase(), id: fullUrlMatch[2] };
  }

  // Pattern 2: <board>/<id>
  const shortMatch = trimmed.match(/^([a-zA-Z0-9_-]+)\/([a-f0-9-]+)$/);
  if (shortMatch) {
    return { board: shortMatch[1].toLowerCase(), id: shortMatch[2] };
  }

  return null;
}

export function stripHtml(html: string): string {
  if (!html) return "";
  return html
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
  const ua = "Mozilla/5.0 (compatible; ashby-cli/1.0)";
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

