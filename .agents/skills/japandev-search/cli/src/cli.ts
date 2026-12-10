#!/usr/bin/env bun
import { runSearch, type SearchOptions } from "./commands/search.ts";
import { runDetail } from "./commands/detail.ts";
import { writeError } from "./helpers.ts";

function printHelp(): void {
  console.log(`
Japan Dev Job Search CLI

Search tech, developer, SDET, and QA jobs in Japan on Japan Dev,
including roles open to applicants applying from abroad with visa sponsorship.

Usage:
  bun run src/cli.ts search [options]
  bun run src/cli.ts detail <id|url> [options]

Commands:
  search                 Search Japan Dev jobs
  detail <id|url>        Fetch full details of a specific job posting

Search Options:
  -q, --query <text>                 Keyword query (e.g. "qa", "engineer", "react")
  -l, --applicant-location <loc>     "apply_from_abroad" or "residents_only"
  -n, --limit <num>                  Max results to return (default: 20)
      --format <json|table|plain>    Output format (default: json)
  -h, --help                         Show this help

Examples:
  bun run src/cli.ts search -q "qa" --format table
  bun run src/cli.ts search -l "apply_from_abroad" --format table
  bun run src/cli.ts detail money-forward/money-forward-staff-quality-engineer-workflow-platform-nagoya-w8wrbo --format plain
`);
}

async function main(): Promise<void> {
  const args = process.argv.slice(2);

  if (args.length === 0 || args.includes("-h") || args.includes("--help")) {
    printHelp();
    process.exit(0);
  }

  const command = args[0];

  if (command === "search") {
    const options: SearchOptions = {};

    for (let i = 1; i < args.length; i++) {
      const arg = args[i];
      if (arg === "-q" || arg === "--query") {
        options.query = args[++i];
      } else if (arg === "-l" || arg === "--applicant-location") {
        options.applicantLocation = args[++i];
      } else if (arg === "-n" || arg === "--limit") {
        options.limit = parseInt(args[++i], 10);
      } else if (arg === "--format") {
        const fmt = args[++i];
        if (fmt === "json" || fmt === "table" || fmt === "plain") {
          options.format = fmt;
        }
      }
    }

    await runSearch(options);
    return;
  }

  if (command === "detail") {
    const target = args[1];
    if (!target) {
      writeError("INVALID_ARGUMENT", "Missing job ID or URL for detail command");
    }

    let format: "json" | "plain" = "json";
    for (let i = 2; i < args.length; i++) {
      if (args[i] === "--format" && args[i + 1]) {
        format = args[i + 1] === "plain" ? "plain" : "json";
        i++;
      }
    }

    await runDetail(target, format);
    return;
  }

  writeError("UNKNOWN_COMMAND", `Unknown command: ${command}`);
}

main().catch((err) => {
  writeError("UNEXPECTED_ERROR", err?.message || String(err));
});
