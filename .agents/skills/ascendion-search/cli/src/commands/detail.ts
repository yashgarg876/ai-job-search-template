import {
  fetchJson,
  buildDetailUrl,
  parsePositionId,
  positionToJobDetail,
  type JobDetail,
  writeError,
} from "../helpers.ts";

export interface DetailOptions {
  format?: "json" | "plain";
}

export async function runDetail(idOrUrl: string, options: DetailOptions = {}): Promise<void> {
  if (!idOrUrl) {
    writeError("INVALID_ARGUMENT", "Missing job ID or URL for detail command");
  }

  const positionId = parsePositionId(idOrUrl);
  const url = buildDetailUrl(positionId);
  const response = await fetchJson(url);

  if (!response?.data) {
    writeError("NOT_FOUND", `Position not found: ${positionId}`);
  }

  const detail = positionToJobDetail(response.data);
  const format = options.format || "plain";

  if (format === "json") {
    process.stdout.write(JSON.stringify(detail, null, 2) + "\n");
    return;
  }

  // Plain text format
  console.log(`\n======================================================`);
  console.log(`${detail.title}`);
  console.log(`======================================================`);
  console.log(`Company:     Ascendion`);
  console.log(`Location:    ${detail.location}`);
  console.log(`Work Mode:   ${detail.workMode || "N/A"}`);
  console.log(`Date Posted: ${detail.date || "N/A"}`);
  if (detail.department) console.log(`Department:  ${detail.department}`);
  if (detail.atsJobId) console.log(`Job ID:      ${detail.atsJobId}`);
  console.log(`URL:         ${detail.url}\n`);
  console.log(`--- DESCRIPTION ---`);
  console.log(detail.description);
  console.log(`\n======================================================\n`);
}
