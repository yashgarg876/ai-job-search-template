import {
  fetchWithRetry,
  parseJobCards,
  type JobResult,
  writeError,
} from "../helpers.ts";

export interface SearchOptions {
  query?: string;
  location?: string;
  jobage?: number;
  page?: number;
  limit?: number;
  format?: "json" | "table" | "plain";
}

export async function runSearch(options: SearchOptions): Promise<void> {
  const pageNum = options.page && options.page > 0 ? options.page : 1;
  const pageIndex = Math.max(0, pageNum - 1);
  const queryParam = options.query ? encodeURIComponent(options.query) : "";

  let url = `https://www.michaelpage.co.jp/en/views/ajax?view_name=job_search&view_display_id=page_1&sort_by=most_recent&page=${pageIndex}`;
  if (queryParam) {
    url += `&search=${queryParam}`;
  }

  const rawJson = await fetchWithRetry(url, 3, {
    "X-Requested-With": "XMLHttpRequest",
    Accept: "application/json, text/javascript, */*; q=0.01",
  });

  if (!rawJson) {
    writeError("EMPTY_RESPONSE", `Received empty response from Michael Page Japan: ${url}`);
  }

  let htmlCombined = "";
  try {
    const data = JSON.parse(rawJson);
    if (Array.isArray(data)) {
      for (const cmd of data) {
        if (cmd && typeof cmd.data === "string" && cmd.data.includes("job-tile")) {
          htmlCombined += cmd.data;
        }
      }
    }
  } catch (e: any) {
    writeError("INVALID_JSON", `Failed to parse AJAX response: ${e?.message || e}`);
  }

  let jobs = parseJobCards(htmlCombined);

  // Client-side filtering
  if (options.location) {
    const locLower = options.location.toLowerCase();
    jobs = jobs.filter((j) => j.location.toLowerCase().includes(locLower));
  }

  if (options.jobage && options.jobage > 0) {
    const cutoff = Date.now() - options.jobage * 86400000;
    jobs = jobs.filter((j) => {
      if (!j.date) return true;
      const jobTime = new Date(j.date).getTime();
      return isNaN(jobTime) || jobTime >= cutoff;
    });
  }

  const limit = options.limit && options.limit > 0 ? options.limit : 20;
  const sliced = jobs.slice(0, limit);
  const format = options.format || "json";

  if (format === "json") {
    const out = {
      meta: {
        count: sliced.length,
        page: pageNum,
      },
      results: sliced,
    };
    process.stdout.write(JSON.stringify(out, null, 2) + "\n");
    return;
  }

  if (format === "table") {
    if (sliced.length === 0) {
      process.stdout.write("No jobs found.\n");
      return;
    }
    const headers = ["ID", "Title", "Company", "Location", "Date", "Salary"];
    const rows = sliced.map((j) => [
      j.id,
      j.title.length > 35 ? j.title.slice(0, 32) + "..." : j.title,
      j.company,
      j.location,
      j.date || "N/A",
      j.salary || "N/A",
    ]);

    const colWidths = headers.map((h, i) =>
      Math.max(h.length, ...rows.map((r) => (r[i] || "").length))
    );

    const pad = (s: string, w: number) => s + " ".repeat(Math.max(0, w - s.length));
    const headerLine = headers.map((h, i) => pad(h, colWidths[i])).join(" | ");
    const sepLine = colWidths.map((w) => "-".repeat(w)).join("-+-");

    process.stdout.write(headerLine + "\n");
    process.stdout.write(sepLine + "\n");
    for (const r of rows) {
      process.stdout.write(r.map((c, i) => pad(c, colWidths[i])).join(" | ") + "\n");
    }
    return;
  }

  if (format === "plain") {
    if (sliced.length === 0) {
      process.stdout.write("No jobs found.\n");
      return;
    }
    for (const j of sliced) {
      process.stdout.write(`Title: ${j.title}\n`);
      process.stdout.write(`Company: ${j.company}\n`);
      process.stdout.write(`Location: ${j.location}\n`);
      process.stdout.write(`Salary: ${j.salary || "N/A"}\n`);
      process.stdout.write(`Date: ${j.date || "N/A"}\n`);
      process.stdout.write(`URL: ${j.url}\n`);
      if (j.snippet) {
        process.stdout.write(`Snippet: ${j.snippet.slice(0, 200)}...\n`);
      }
      process.stdout.write("\n---\n\n");
    }
  }
}

