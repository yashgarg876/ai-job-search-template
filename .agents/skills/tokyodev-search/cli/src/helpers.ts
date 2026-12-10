const USER_AGENT = "Mozilla/5.0 (compatible; tokyodev-cli/1.0)";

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
  const companyRegex = /<li id="company_([^"]+)">(.*?)(?=<li id="company_|$|<\/ul>)/gs;
  let compMatch: RegExpExecArray | null;

  while ((compMatch = companyRegex.exec(html)) !== null) {
    const compId = compMatch[1];
    const block = compMatch[2];

    const compNameMatch = /<h3[^>]*>(.*?)<\/h3>|<a[^>]*href="\/companies\/[^"]+"[^>]*>([^<]+)<\/a>/s.exec(block);
    let compName = compId;
    if (compNameMatch) {
      const rawComp = (compNameMatch[1] || compNameMatch[2] || compId);
      compName = rawComp.replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim();
    }

    const jobRegex = /<a[^>]*href="(\/companies\/[^/]+\/jobs\/([^"]+))"[^>]*>(.*?)<\/a>/gs;
    let jobMatch: RegExpExecArray | null;

    while ((jobMatch = jobRegex.exec(block)) !== null) {
      const jobPath = jobMatch[1];
      const jobSlug = jobMatch[2];
      const rawTitle = jobMatch[3].replace(/<[^>]+>/g, " ").trim();
      const title = rawTitle
        .replace(/&amp;/g, "&")
        .replace(/&lt;/g, "<")
        .replace(/&gt;/g, ">")
        .replace(/&quot;/g, '"')
        .replace(/&#39;/g, "'")
        .replace(/\s+/g, " ");

      const jobPos = jobMatch.index;
      const snippet = block.slice(jobPos, jobPos + 800);

      let salary: string | null = null;
      const salaryMatch = /href="\/jobs\/salary-data"[^>]*>([^<]+)<\/a>/.exec(snippet);
      if (salaryMatch) {
        salary = salaryMatch[1].trim();
      }

      const tags: string[] = [];
      const tagRegex = /href="\/jobs\/([^"]+)"[^>]*>([^<]+)<\/a>/g;
      let tagMatch: RegExpExecArray | null;
      while ((tagMatch = tagRegex.exec(snippet)) !== null) {
        const tagName = tagMatch[2].trim();
        if (tagName && !tagName.includes("¥")) {
          tags.push(tagName);
        }
      }

      let location = "Tokyo, Japan";
      if (tags.some((t) => t.toLowerCase().includes("fully remote"))) {
        location = "Remote, Japan";
      } else if (tags.some((t) => t.toLowerCase().includes("partially remote"))) {
        location = "Hybrid / Tokyo, Japan";
      }

      results.push({
        id: `${compId}/${jobSlug}`,
        title,
        company: compName,
        location,
        date: null,
        url: `https://www.tokyodev.com${jobPath}`,
        salary,
        tags
      });
    }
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

  if (!description) {
    const titleMatch = /<title>(.*?)<\/title>/i.exec(html);
    if (titleMatch) {
      const parts = titleMatch[1].split("-");
      if (parts.length > 0) title = parts[0].trim();
    }
    const descMatch = /<div[^>]*class="[^"]*prose[^"]*"[^>]*>(.*?)<\/div>\s*<(?:div|section)/s.exec(html);
    if (descMatch) {
      description = descMatch[1].replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim();
    }
  } else {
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
    company: company || "TokyoDev Partner",
    location: "Tokyo, Japan",
    date: datePosted,
    deadline,
    url,
    description,
    employmentType
  };
}
