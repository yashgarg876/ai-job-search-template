import {
  fetchWithRetry,
  parseJobCards,
  parseJobDetail,
  type JobDetail,
  writeError,
} from "../helpers.ts";

export interface DetailOptions {
  format?: "plain" | "json";
}

export async function runDetail(idOrUrl: string, options: DetailOptions): Promise<void> {
  if (!idOrUrl || !idOrUrl.trim()) {
    writeError("INVALID_ARGUMENT", "A job reference ID or URL is required for detail lookup.");
  }

  const trimmed = idOrUrl.trim();
  let targetUrl = "";
  let resolvedId = trimmed;

  if (trimmed.startsWith("http://") || trimmed.startsWith("https://")) {
    targetUrl = trimmed;
    const refMatch = trimmed.match(/\/ref\/([^/?#]+)/i);
    if (refMatch) resolvedId = refMatch[1];
  } else {
    // Attempt lookup via search to find real canonical URL
    const lookupUrl = `https://www.michaelpage.co.jp/en/views/ajax?view_name=job_search&view_display_id=page_1&search=${encodeURIComponent(trimmed)}`;
    const rawJson = await fetchWithRetry(lookupUrl, 3, {
      "X-Requested-With": "XMLHttpRequest",
      Accept: "application/json, text/javascript, */*; q=0.01",
    });

    if (rawJson) {
      try {
        const data = JSON.parse(rawJson);
        if (Array.isArray(data)) {
          let html = "";
          for (const cmd of data) {
            if (cmd && typeof cmd.data === "string" && cmd.data.includes("job-tile")) {
              html += cmd.data;
            }
          }
          const jobs = parseJobCards(html);
          const exact = jobs.find((j) => j.id.toLowerCase() === trimmed.toLowerCase()) || jobs[0];
          if (exact) {
            targetUrl = exact.url;
            resolvedId = exact.id;
          }
        }
      } catch {
        // Continue to fallback
      }
    }

    if (!targetUrl) {
      // Fallback direct URL pattern
      targetUrl = `https://www.michaelpage.co.jp/job-detail/role/ref/${trimmed}?lang=en`;
    }
  }

  // Ensure ?lang=en is present for English view
  if (!targetUrl.includes("lang=")) {
    targetUrl += (targetUrl.includes("?") ? "&" : "?") + "lang=en";
  }

  const html = await fetchWithRetry(targetUrl);
  if (!html) {
    writeError("NOT_FOUND", `Job posting not found for ID or URL: ${idOrUrl}`);
  }

  const detail: JobDetail = parseJobDetail(html, targetUrl, resolvedId);
  const format = options.format || "plain";

  if (format === "json") {
    process.stdout.write(JSON.stringify(detail, null, 2) + "\n");
    return;
  }

  process.stdout.write(`Title: ${detail.title}\n`);
  process.stdout.write(`Company: ${detail.company}\n`);
  process.stdout.write(`Location: ${detail.location}\n`);
  if (detail.salary) process.stdout.write(`Salary: ${detail.salary}\n`);
  if (detail.date) process.stdout.write(`Date Posted: ${detail.date}\n`);
  process.stdout.write(`URL: ${detail.url}\n\n`);
  process.stdout.write(`Description:\n${detail.description}\n`);
}

