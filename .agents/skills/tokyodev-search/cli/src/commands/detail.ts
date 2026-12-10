import { fetchWithRetry, parseDetail, writeError } from "../helpers.ts";

export async function runDetail(target: string, format = "json"): Promise<void> {
  if (!target) {
    writeError("INVALID_ARGUMENT", "Job ID or URL is required for detail");
  }

  let url = target;
  let id = target;

  if (!target.startsWith("http://") && !target.startsWith("https://")) {
    if (target.startsWith("/")) {
      url = `https://www.tokyodev.com${target}`;
    } else {
      url = `https://www.tokyodev.com/companies/${target}`;
    }
  }

  const html = await fetchWithRetry(url);
  if (!html) {
    writeError("NOT_FOUND", `Could not find job posting at ${url}`);
  }

  const detail = parseDetail(html, url, id);

  if (format === "json") {
    process.stdout.write(JSON.stringify(detail, null, 2) + "\n");
    return;
  }

  // Plain format
  console.log(`Title: ${detail.title}`);
  console.log(`Company: ${detail.company}`);
  console.log(`Location: ${detail.location}`);
  if (detail.date) console.log(`Date Posted: ${detail.date}`);
  if (detail.deadline) console.log(`Deadline: ${detail.deadline}`);
  if (detail.employmentType) console.log(`Employment Type: ${detail.employmentType}`);
  console.log(`URL: ${detail.url}`);
  console.log("\n--- Description ---\n");
  console.log(detail.description);
}
