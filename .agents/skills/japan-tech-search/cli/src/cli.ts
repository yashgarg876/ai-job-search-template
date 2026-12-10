#!/usr/bin/env bun
import { runSearch, type SearchOptions } from "./commands/search.ts";
import { runDetail, type DetailOptions } from "./commands/detail.ts";
import { writeJsonError } from "./helpers.ts";

function printHelp(): void {
  console.log(`
Japan Tech Direct Careers Search CLI (japan-tech-search-cli)

Search active job listings directly across PayPay, Mercari, SmartNews, CADDi, and Rakuten.

Usage:
  bun run src/cli.ts search [options]
  bun run src/cli.ts detail <id|url> [options]

Commands:
  search                Search active job listings across targeted Japanese tech companies
  detail <id|url>       Fetch full description and details for a specific posting

Search Options:
  -c, --company <names> Target company: paypay, mercari, smartnews, caddi, rakuten, or comma-separated list (default: all)
  -q, --query <text>    Filter jobs by title, skill, or keyword (e.g. "SDET", "QA", "Java")
  -l, --location <text> Filter by location (e.g. "Tokyo", "Hybrid", "Remote")
  --jobage <days>       Filter listings posted within N days (default: 1 day / 24 hrs, 0 for all)
  -n, --limit <number>  Maximum results to return (default: 30)
  --format <fmt>        Output format: json | table | plain (default: json)

Detail Options:
  --format <fmt>        Output format: plain | json (default: plain)

Examples:
  bun run src/cli.ts search -q "SDET" --format table
  bun run src/cli.ts search -c paypay,rakuten -q "QA"
  bun run src/cli.ts search -c mercari -l "Tokyo"
  bun run src/cli.ts detail paypay/4090172004
  bun run src/cli.ts detail https://apply.workable.com/mercari/j/ABCCD64E66/ --format json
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
      if (arg === "-c" || arg === "--company") {
        options.company = args[++i];
      } else if (arg === "-q" || arg === "--query") {
        options.query = args[++i];
      } else if (arg === "-l" || arg === "--location") {
        options.location = args[++i];
      } else if (arg === "--jobage") {
        options.jobage = parseInt(args[++i], 10);
      } else if (arg === "-n" || arg === "--limit") {
        options.limit = parseInt(args[++i], 10);
      } else if (arg === "--format") {
        const fmt = args[++i] as any;
        if (fmt === "json" || fmt === "table" || fmt === "plain") {
          options.format = fmt;
        } else {
          writeJsonError(`Invalid format: ${fmt}. Use json, table, or plain.`, "INVALID_ARGUMENT");
        }
      } else {
        writeJsonError(`Unknown search flag: ${arg}`, "INVALID_ARGUMENT");
      }
    }

    await runSearch(options);
    process.exit(0);
  }

  if (command === "detail") {
    const idOrUrl = args[1];
    if (!idOrUrl || idOrUrl.startsWith("-")) {
      writeJsonError("detail command requires a job ID or URL", "MISSING_ARGUMENT");
    }

    const options: DetailOptions = {};
    for (let i = 2; i < args.length; i++) {
      const arg = args[i];
      if (arg === "--format") {
        const fmt = args[++i] as any;
        if (fmt === "json" || fmt === "plain") {
          options.format = fmt;
        } else {
          writeJsonError(`Invalid format: ${fmt}. Use json or plain.`, "INVALID_ARGUMENT");
        }
      } else {
        writeJsonError(`Unknown detail flag: ${arg}`, "INVALID_ARGUMENT");
      }
    }

    await runDetail(idOrUrl, options);
    process.exit(0);
  }

  writeJsonError(`Unknown command: ${command}. Use "search" or "detail".`, "UNKNOWN_COMMAND");
}

main().catch((err) => {
  writeJsonError(err?.message || String(err), "UNEXPECTED_ERROR");
});
