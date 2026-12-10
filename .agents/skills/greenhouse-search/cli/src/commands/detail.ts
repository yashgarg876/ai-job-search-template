import {
  parseGreenhouseJobUrl,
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
  const parsed = parseGreenhouseJobUrl(options.idOrUrl);
  if (!parsed) {
    writeJsonError(
      `Invalid Greenhouse job identifier or URL: ${options.idOrUrl}. Expected format: <board>/jobs/<id>, <board>/<id>, or https://job-boards.greenhouse.io/<board>/jobs/<id>`,
      "BAD_ID",
      1
    );
  }

  const { board, id } = parsed;
  const apiUrl = `https://boards-api.greenhouse.io/v1/boards/${encodeURIComponent(board)}/jobs/${encodeURIComponent(id)}`;

  try {
    const res = await fetchWithRetry(apiUrl);
    if (res.status === 404) {
      writeJsonError(`Job posting not found on Greenhouse board '${board}' (ID: ${id})`, "NOT_FOUND", 1);
    }
    if (!res.ok) {
      writeJsonError(`Greenhouse API error: HTTP ${res.status} ${res.statusText}`, "API_ERROR", 1);
    }

    const data = (await res.json()) as any;
    const company = board.charAt(0).toUpperCase() + board.slice(1);
    const cleanContent = data.content ? stripHtml(data.content) : "";

    const detailPayload = {
      id: `${board}/${data.id}`,
      title: data.title || "Untitled",
      company,
      board,
      location: data.location?.name || "Unspecified",
      date: parseDate(data.updated_at),
      deadline: null,
      url: data.absolute_url || `https://job-boards.greenhouse.io/${board}/jobs/${data.id}`,
      applyUrl: data.absolute_url ? `${data.absolute_url}#app` : `https://job-boards.greenhouse.io/${board}/jobs/${data.id}#app`,
      departments: (data.departments || []).map((d: any) => d.name),
      offices: (data.offices || []).map((o: any) => o.name),
      description: cleanContent
    };

    if (options.format === "plain") {
      console.log(`Title:       ${detailPayload.title}`);
      console.log(`Company:     ${detailPayload.company} (Board: ${detailPayload.board})`);
      console.log(`Location:    ${detailPayload.location}`);
      console.log(`Date:        ${detailPayload.date || "N/A"}`);
      console.log(`URL:         ${detailPayload.url}`);
      console.log(`Apply URL:   ${detailPayload.applyUrl}`);
      if (detailPayload.departments.length > 0) {
        console.log(`Departments: ${detailPayload.departments.join(", ")}`);
      }
      console.log("\n--- Description ---");
      console.log(detailPayload.description);
    } else {
      console.log(JSON.stringify(detailPayload, null, 2));
    }
  } catch (err: any) {
    writeJsonError(`Failed to fetch job detail: ${err.message}`, "FETCH_ERROR", 1);
  }
}
