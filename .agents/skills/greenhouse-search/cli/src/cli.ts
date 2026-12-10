#!/usr/bin/env bun
import { runSearch, type SearchOptions } from "./commands/search.ts";
import { runDetail } from "./commands/detail.ts";
import { writeJsonError } from "./helpers.ts";

function printHelp(): void {
  console.log(`
Greenhouse Job Boards Search CLI

Search job boards and listings hosted on https://job-boards.greenhouse.io/ and
https://boards.greenhouse.io/ (official Greenhouse public ATS endpoints).

Usage:
  bun run src/cli.ts search [options]
  bun run src/cli.ts detail <id|url> [options]

Commands:
  search                 Search jobs on Greenhouse job boards
  detail <id|url>        Fetch full details of a specific posting

Search Options:
  -b, --board <name>                 Greenhouse board token (e.g. "stripe", "figma", "airbnb")
                                     Can be a comma-separated list of boards.
                                     Defaults to curated list of premier tech/fintech boards.
  -q, --query <text>                 Keyword query to match on title, department, or description
  -l, --location <text>              Filter by location (e.g. "Remote", "India", "San Francisco")
      --jobage <days>                Maximum posting age in days
  -n, --limit <num>                  Maximum results to return (default: 20)
      --format <json|table|plain>    Output format (default: json)
  -h, --help                         Show this help

Detail Options:
      --format <json|plain>          Output format (default: json)

Examples:
  # Search for SDET / QA across curated top tech companies on Greenhouse
  bun run src/cli.ts search -q "sdet" -l "remote" --format table

  # Search specific company boards
  bun run src/cli.ts search --board stripe,figma -q "engineer" --format json

  # Search Stripe specifically
  bun run src/cli.ts search --board stripe -q "test"

  # Inspect a posting detail
  bun run src/cli.ts detail figma/5426468004 --format plain
  bun run src/cli.ts detail https://job-boards.greenhouse.io/figma/jobs/5426468004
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
      if (arg === "-b" || arg === "--board") {
        options.board = args[++i];
      } else if (arg === "-q" || arg === "--query") {
        options.query = args[++i];
      } else if (arg === "-l" || arg === "--location") {
        options.location = args[++i];
      } else if (arg === "--jobage") {
        options.jobage = parseInt(args[++i], 10);
      } else if (arg === "-n" || arg === "--limit") {
        options.limit = parseInt(args[++i], 10);
      } else if (arg === "--format") {
        const fmt = args[++i];
        if (fmt === "json" || fmt === "table" || fmt === "plain") {
          options.format = fmt;
        }
      } else {
        writeJsonError(`Unknown flag: ${arg}`, "UNKNOWN_FLAG", 1);
      }
    }

    await runSearch(options);
    return;
  }

  if (command === "detail") {
    const target = args[1];
    if (!target) {
      writeJsonError("Missing job ID or URL for detail command", "INVALID_ARGUMENT", 1);
    }

    let format: "json" | "plain" = "json";
    for (let i = 2; i < args.length; i++) {
      if (args[i] === "--format" && args[i + 1]) {
        format = args[i + 1] === "plain" ? "plain" : "json";
        i++;
      } else {
        writeJsonError(`Unknown flag: ${args[i]}`, "UNKNOWN_FLAG", 1);
      }
    }

    await runDetail({ idOrUrl: target, format });
    return;
  }

  writeJsonError(`Unknown command: ${command}`, "UNKNOWN_COMMAND", 1);
}

main().catch((err) => {
  writeJsonError(err?.message || String(err), "UNEXPECTED_ERROR", 1);
});
