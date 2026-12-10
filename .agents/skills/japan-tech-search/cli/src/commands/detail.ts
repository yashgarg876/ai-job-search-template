import { fetchWithTimeout, stripHtml, writeJsonError } from "../helpers.ts";

export interface DetailOptions {
  format?: "plain" | "json";
}

export async function runDetail(idOrUrl: string, options: DetailOptions): Promise<void> {
  const input = idOrUrl.trim();
  const format = options.format || "plain";

  // Case 1: PayPay Greenhouse
  if (input.includes("paypay") || input.includes("greenhouse.io")) {
    const idMatch = input.match(/\/(\d+)$/) || input.match(/paypay\/(\d+)/);
    const jobId = idMatch ? idMatch[1] : input;

    try {
      const res = await fetchWithTimeout(`https://boards-api.greenhouse.io/v1/boards/paypay/jobs/${jobId}`);
      if (!res.ok) {
        writeJsonError(`PayPay job ${jobId} not found (${res.status})`, "NOT_FOUND");
      }
      const data = (await res.json()) as any;
      const card = {
        id: `paypay/${data.id}`,
        title: data.title,
        company: "PayPay",
        location: data.location?.name || "Tokyo, Japan",
        url: data.absolute_url || `https://job-boards.greenhouse.io/paypay/jobs/${jobId}`,
        content: stripHtml(data.content || ""),
        departments: (data.departments || []).map((d: any) => d.name),
        offices: (data.offices || []).map((o: any) => o.name)
      };

      if (format === "json") {
        console.log(JSON.stringify(card, null, 2));
      } else {
        console.log(`Title: ${card.title}`);
        console.log(`Company: ${card.company}`);
        console.log(`Location: ${card.location}`);
        console.log(`Apply URL: ${card.url}`);
        console.log("\nDescription:\n");
        console.log(card.content);
      }
      return;
    } catch (e: any) {
      writeJsonError(`Failed to fetch PayPay details: ${e?.message || e}`, "NETWORK_ERROR");
    }
  }

  // Case 2: Workable (Mercari, SmartNews, CADDi)
  const workableMatch = input.match(/apply\.workable\.com\/([a-zA-Z0-9_-]+)\/j\/([a-zA-Z0-9]+)/) || input.match(/^([a-zA-Z0-9_-]+)\/([a-zA-Z0-9]+)$/);
  if (workableMatch) {
    const account = workableMatch[1];
    const shortcode = workableMatch[2];

    try {
      const mdUrl = `https://apply.workable.com/${account}/jobs/view/${shortcode}.md`;
      const res = await fetchWithTimeout(mdUrl);
      if (!res.ok) {
        writeJsonError(`Workable job ${shortcode} not found on ${account} (${res.status})`, "NOT_FOUND");
      }
      const markdown = await res.text();
      const firstLine = markdown.split("\n")[0].replace(/^#\s*/, "").trim();
      const card = {
        id: `${account}/${shortcode}`,
        title: firstLine || `${account} Role`,
        company: account.charAt(0).toUpperCase() + account.slice(1),
        url: `https://apply.workable.com/${account}/j/${shortcode}/`,
        content: markdown
      };

      if (format === "json") {
        console.log(JSON.stringify(card, null, 2));
      } else {
        console.log(markdown);
      }
      return;
    } catch (e: any) {
      writeJsonError(`Failed to fetch Workable details: ${e?.message || e}`, "NETWORK_ERROR");
    }
  }

  // Case 3: Rakuten
  if (input.includes("rakuten")) {
    const url = input.startsWith("http") ? input : `https://japan-job-en.rakuten.careers/job/${input}`;
    try {
      const res = await fetchWithTimeout(url);
      if (!res.ok) {
        writeJsonError(`Rakuten job not found (${res.status})`, "NOT_FOUND");
      }
      const html = await res.text();
      const titleMatch = html.match(/<h1[^>]*>([\s\S]*?)<\/h1>/i) || html.match(/<h2>([\s\S]*?)<\/h2>/i);
      const title = titleMatch ? stripHtml(titleMatch[1]) : "Rakuten Role";
      const descMatch = html.match(/<div class="job-description"[^>]*>([\s\S]*?)<\/div>/i) || html.match(/<section class="job-description"[^>]*>([\s\S]*?)<\/section>/i);
      const content = descMatch ? stripHtml(descMatch[1]) : "Detailed description available on Rakuten careers portal.";

      const card = {
        id: input,
        title,
        company: "Rakuten",
        location: "Tokyo, Japan",
        url,
        content
      };

      if (format === "json") {
        console.log(JSON.stringify(card, null, 2));
      } else {
        console.log(`Title: ${card.title}`);
        console.log(`Company: ${card.company}`);
        console.log(`Apply URL: ${card.url}`);
        console.log("\nDescription:\n");
        console.log(card.content);
      }
      return;
    } catch (e: any) {
      writeJsonError(`Failed to fetch Rakuten details: ${e?.message || e}`, "NETWORK_ERROR");
    }
  }

  writeJsonError(`Unrecognized job ID or URL format: ${input}`, "INVALID_ARGUMENT");
}
