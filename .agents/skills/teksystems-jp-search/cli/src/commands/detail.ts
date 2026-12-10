import { fetchUrl, parseDetail, type JobDetail, writeError } from "../helpers.ts";

export interface DetailOptions {
  format?: "json" | "plain";
}

export async function runDetail(idOrUrl: string, options: DetailOptions = {}): Promise<void> {
  if (!idOrUrl) {
    writeError("INVALID_ARGUMENT", "Missing job ID or URL for detail command");
  }

  let targetUrl: string;
  let id: string;

  if (idOrUrl.startsWith("http://") || idOrUrl.startsWith("https://")) {
    targetUrl = idOrUrl;
    const m = targetUrl.match(/\/([a-f0-9-]+)(?:\?.*)?$/i);
    id = m ? m[1] : targetUrl;
  } else if (idOrUrl.startsWith("/job/")) {
    targetUrl = `https://jobs.en-jp.teksystems.com${idOrUrl}`;
    const m = targetUrl.match(/\/([a-f0-9-]+)(?:\?.*)?$/i);
    id = m ? m[1] : idOrUrl;
  } else {
    // Treat as raw UUID or ID
    id = idOrUrl;
    targetUrl = `https://jobs.en-jp.teksystems.com/job/view/${id}`;
  }

  // Follow redirect from http if needed
  const fetchTarget = targetUrl.replace(/^https:/, "http:");
  const res = await fetchUrl(fetchTarget);
  if (!res.text) {
    writeError("NOT_FOUND", `Could not retrieve job detail for: ${idOrUrl}`);
  }

  const detail = parseDetail(res.text, targetUrl, id);
  const format = options.format || "plain";

  if (format === "json") {
    process.stdout.write(JSON.stringify(detail, null, 2) + "\n");
    return;
  }

  // Plain text format
  console.log(`\n======================================================`);
  console.log(`${detail.title}`);
  console.log(`======================================================`);
  console.log(`Company:     ${detail.company}`);
  console.log(`Location:    ${detail.location}`);
  console.log(`Date Posted: ${detail.date || "N/A"}`);
  if (detail.deadline) console.log(`Deadline:    ${detail.deadline}`);
  if (detail.employmentType) console.log(`Type:        ${detail.employmentType}`);
  console.log(`URL:         ${detail.url}\n`);
  console.log(`--- DESCRIPTION ---`);
  console.log(detail.description);
  console.log(`\n======================================================\n`);
}
