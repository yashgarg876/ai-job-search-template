#!/usr/bin/env bun
import { runSearch, type SearchOptions } from "./commands/search.ts";
import { runDetail, type DetailOptions } from "./commands/detail.ts";
import { writeError } from "./helpers.ts";

function printHelp(): void {
  console.log(`
TEKsystems Japan Job Search CLI (teksystems-jp-cli)

Usage:
  bun run src/cli.ts search [options]
  bun run src/cli.ts detail <id|url> [options]

Commands:
  search                Search active job listings on TEKsystems Japan portal
  detail <id|url>       Fetch full description and details for a specific posting

Search Options:
  -q, --query <text>    Filter jobs by title, skill, or keyword (e.g. "SDET", "QA", "Java")
  -l, --location <text> Filter by location (e.g. "Tokyo", "Osaka", "Remote")
  --jobage <days>       Filter listings posted within N days
  --page <number>       Page number (default: 1)
  -n, --limit <number>  Maximum results to return (default: 20)
  --format <fmt>        Output format: json | table | plain (default: json)

Detail Options:
  --format <fmt>        Output format: plain | json (default: plain)

Examples:
  bun run src/cli.ts search -q "QA Automation" --format table
  bun run src/cli.ts search -q "SDET" --location "Tokyo" --format plain
  bun run src/cli.ts detail b4d7c091-c949-11f1-ab76-02420a6c7775
  bun run src/cli.ts detail https://jobs.en-jp.teksystems.com/job/view/b4d7c091-c949-11f1-ab76-02420a6c7775 --format json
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
      } else if (arg === "-l" || arg === "--location") {
        options.location = args[++i];
      } else if (arg === "--jobage") {
        options.jobage = parseInt(args[++i], 10);
      } else if (arg === "--page") {
        options.page = parseInt(args[++i], 10);
      } else if (arg === "-n" || arg === "--limit") {
        options.limit = parseInt(args[++i], 10);
      } else if (arg === "--format") {
        const fmt = args[++i] as any;
        if (fmt === "json" || fmt === "table" || fmt === "plain") {
          options.format = fmt;
        } else {
          writeError("INVALID_ARGUMENT", `Invalid format: ${fmt}. Use json, table, or plain.`);
        }
      } else {
        writeError("INVALID_ARGUMENT", `Unknown search flag: ${arg}`);
      }
    }

    await runSearch(options);
    process.exit(0);
  }

  if (command === "detail") {
    const idOrUrl = args[1];
    if (!idOrUrl || idOrUrl.startsWith("-")) {
      writeError("MISSING_ARGUMENT", "detail command requires a job ID or URL");
    }

    const options: DetailOptions = {};
    for (let i = 2; i < args.length; i++) {
      const arg = args[i];
      if (arg === "--format") {
        const fmt = args[++i] as any;
        if (fmt === "json" || fmt === "plain") {
          options.format = fmt;
        } else {
          writeError("INVALID_ARGUMENT", `Invalid format: ${fmt}. Use json or plain.`);
        }
      } else {
        writeError("INVALID_ARGUMENT", `Unknown detail flag: ${arg}`);
      }
    }

    await runDetail(idOrUrl, options);
    process.exit(0);
  }

  writeError("UNKNOWN_COMMAND", `Unknown command '${command}'. Use 'search' or 'detail'.`);
}

main().catch((err) => {
  writeError("UNHANDLED_EXCEPTION", err?.message || String(err));
});
