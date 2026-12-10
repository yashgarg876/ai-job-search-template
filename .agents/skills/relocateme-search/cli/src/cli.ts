#!/usr/bin/env bun
import { runSearch, type SearchOptions } from "./commands/search.ts";
import { runDetail, type DetailOptions } from "./commands/detail.ts";
import { writeJsonError } from "./helpers.ts";

function printHelp(): void {
  console.log(`
Relocate.me Search CLI (relocateme-cli)

Search curated international tech jobs that offer relocation support and visa sponsorship.

Usage:
  bun run src/cli.ts search [options]
  bun run src/cli.ts detail <id|url> [options]

Commands:
  search                Search active job listings on Relocate.me
  detail <id|url>       Fetch full description and perks for a specific posting

Search Options:
  -q, --query <text>    Filter jobs by title, skill, or keyword (e.g. "QA", "SDET", "Automation")
  -c, --country <name>  Filter by country (e.g. "Japan", "Germany", "Netherlands")
  -l, --location <text> Filter by city or location (e.g. "Tokyo", "Berlin", "Amsterdam")
  --jobage <days>       Filter listings posted within N days (default: 1 day / 24 hrs, 0 for all)
  -n, --limit <number>  Maximum results to return (default: 30)
  --format <fmt>        Output format: json | table | plain (default: json)

Detail Options:
  --format <fmt>        Output format: plain | json (default: plain)

Examples:
  bun run src/cli.ts search -q "QA" --jobage 0 --format table
  bun run src/cli.ts search -q "SDET" --jobage 1
  bun run src/cli.ts search -c "Japan" -q "Automation"
  bun run src/cli.ts detail japan/tokyo/paypay-card/automation-qa-engineer-10182 --format json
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
      } else if (arg === "-c" || arg === "--country") {
        options.country = args[++i];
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
