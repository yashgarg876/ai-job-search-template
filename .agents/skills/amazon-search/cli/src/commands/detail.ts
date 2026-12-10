import {
  fetchJson,
  amazonJobToResult,
  cleanHtml,
  type JobResult,
  writeError,
  extractAmazonJobId,
  BASE_URL,
} from "../helpers.ts";

export interface DetailOptions {
  format?: "plain" | "json";
}

export async function runDetail(idOrUrl: string, options: DetailOptions = {}): Promise<void> {
  const jobId = extractAmazonJobId(idOrUrl);
  if (!jobId) {
    writeError("INVALID_ARGUMENT", "Could not extract Amazon Job ID from input");
  }

  const searchUrl = `${BASE_URL}/en/search.json?base_query=${encodeURIComponent(jobId)}`;
  const data = await fetchJson(searchUrl);

  let job: JobResult | null = null;
  if (data?.jobs && Array.isArray(data.jobs)) {
    const matched = data.jobs.find((j: any) => String(j.id_icims || j.id) === jobId || String(j.job_path || "").includes(jobId));
    if (matched) {
      job = amazonJobToResult(matched);
    } else if (data.jobs.length > 0) {
      job = amazonJobToResult(data.jobs[0]);
    }
  }

  if (!job) {
    writeError("NOT_FOUND", `Job ${jobId} not found on Amazon Jobs`);
  }

  const format = options.format || "plain";

  if (format === "json") {
    process.stdout.write(JSON.stringify(job, null, 2) + "\n");
    return;
  }

  console.log(`=== ${job.title} ===`);
  console.log(`Company:   Amazon`);
  console.log(`Location:  ${job.location}`);
  console.log(`Date:      ${job.date || "N/A"}`);
  console.log(`URL:       ${job.url}`);
  console.log(`Work Mode: ${job.workMode || "N/A"}`);
  console.log("\n--- Description ---");
  console.log(job.description || job.snippet || "No description provided");
}
