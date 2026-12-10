import {
  parseAshbyJobUrl,
  writeJsonError,
  fetchWithRetry,
  stripHtml,
  parseDate
} from "../helpers.ts";

export interface DetailOptions {
  idOrUrl: string;
  format?: "json" | "plain";
}

export async function runDetail(options: DetailOptions): Promise<void> {
  const parsed = parseAshbyJobUrl(options.idOrUrl);
  if (!parsed) {
    writeJsonError(
      `Invalid Ashby job identifier or URL: ${options.idOrUrl}. Expected format: <company>/<id> or https://jobs.ashbyhq.com/<company>/<id>`,
      "BAD_ID",
      1
    );
  }

  const { board, id } = parsed;
  const apiUrl = `https://api.ashbyhq.com/posting-api/job-board/${encodeURIComponent(board)}`;

  try {
    const res = await fetchWithRetry(apiUrl);
    if (res.status === 404) {
      writeJsonError(`Job board not found on Ashby for '${board}'`, "NOT_FOUND", 1);
    }
    if (!res.ok) {
      writeJsonError(`Ashby API error: HTTP ${res.status} ${res.statusText}`, "API_ERROR", 1);
    }

    const data = (await res.json()) as { jobs?: any[] };
    const job = (data.jobs || []).find((j) => j.id === id);

    if (!job) {
      writeJsonError(`Job posting not found on Ashby board '${board}' (ID: ${id})`, "NOT_FOUND", 1);
    }

    const company = board.charAt(0).toUpperCase() + board.slice(1);
    const cleanContent = job.descriptionPlain || (job.descriptionHtml ? stripHtml(job.descriptionHtml) : "");
    const locName = job.location || job.address?.postalAddress?.addressLocality || (job.isRemote ? "Remote" : "Unspecified");

    const detailPayload = {
      id: `${board}/${job.id}`,
      title: job.title || "Untitled",
      company,
      board,
      location: locName,
      date: parseDate(job.publishedAt),
      deadline: null,
      url: job.jobUrl || `https://jobs.ashbyhq.com/${board}/${job.id}`,
      applyUrl: job.applyUrl || `${job.jobUrl}/application`,
      departments: job.department ? [job.department] : [],
      description: cleanContent
    };

    if (options.format === "plain") {
      console.log(`Title:       ${detailPayload.title}`);
      console.log(`Company:     ${detailPayload.company} (Board: ${detailPayload.board})`);
      console.log(`Location:    ${detailPayload.location}`);
      console.log(`Date:        ${detailPayload.date || "N/A"}`);
      console.log(`URL:         ${detailPayload.url}`);
      console.log(`Apply URL:   ${detailPayload.applyUrl}`);
      console.log("\nDescription:\n");
      console.log(detailPayload.description);
    } else {
      console.log(JSON.stringify(detailPayload, null, 2));
    }
  } catch (err: any) {
    writeJsonError(`Failed to fetch Ashby job detail: ${err.message}`, "NETWORK_ERROR", 1);
  }
}

