#!/usr/bin/env bun
import { runSearch, type SearchOptions } from "./commands/search.ts";
import { runDetail, type DetailOptions } from "./commands/detail.ts";
import { writeJsonError } from "./helpers.ts";

function printUsage(): void {
  console.log(`
Ashby Job Search CLI (ashby-cli)

Search job boards and postings hosted on https://jobs.ashbyhq.com/

Usage:
  bun run src/cli.ts search [options]
  bun run src/cli.ts detail <id|url> [options]

Commands:
  search                Search active job listings across Ashby tech boards
  detail <id|url>       Fetch full description for a specific posting

Search Options:
  -b, --board <names>   Comma-separated Ashby board names (e.g. "airapps,linear,sentry,deel")
  -q, --query <text>    Filter jobs by title, keyword, or team (e.g. "SDET", "QA", "Automation")
  -l, --location <text> Filter by location / country (e.g. "Remote", "Europe", "London")
  --jobage <days>       Filter listings updated within N days (0 for all)
  -n, --limit <number>  Maximum results to return
  --format <fmt>        Output format: json | table | plain (default: json)

Detail Options:
  --format <fmt>        Output format: plain | json (default: json)

Examples:
  bun run src/cli.ts search -q "QA" --format table
  bun run src/cli.ts search --board airapps,linear -q "Engineer"
  bun run src/cli.ts detail airapps/5ad3a417-77f2-42dc-b55c-39d9820f29f6
  bun run src/cli.ts detail https://jobs.ashbyhq.com/airapps/5ad3a417-77f2-42dc-b55c-39d9820f29f6
`);
}

async function main(): Promise<void> {
  const args = process.argv.slice(2);
  const command = args[0];

  if (!command || command === "--help" || command === "-h") {
    printUsage();
    process.exit(0);
  }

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
      }
    }
    await runSearch(options);
  } else if (command === "detail") {
    const idOrUrl = args[1];
    if (!idOrUrl || idOrUrl.startsWith("-")) {
      writeJsonError("Missing job identifier or URL for detail command", "BAD_ARGS", 1);
    }
    const options: DetailOptions = { idOrUrl };
    for (let i = 2; i < args.length; i++) {
      const arg = args[i];
      if (arg === "--format") {
        const fmt = args[++i];
        if (fmt === "json" || fmt === "plain") {
          options.format = fmt;
        }
      }
    }
    await runDetail(options);
  } else {
    writeJsonError(`Unknown command: ${command}. Use 'search' or 'detail'.`, "BAD_CMD", 1);
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});

