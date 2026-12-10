---
name: greenhouse-search
version: 1.0.0
description: >
  Search job boards and postings hosted on Greenhouse (job-boards.greenhouse.io
  and boards.greenhouse.io) for top tech and fintech companies or specific company boards.
  Trigger phrases: greenhouse, greenhouse job boards, job-boards.greenhouse.io,
  boards.greenhouse.io, greenhouse search, greenhouse sdet, search greenhouse.
context: fork
enabled: true
allowed-tools: Bash(bun run .agents/skills/greenhouse-search/cli/src/cli.ts *)
---

# Greenhouse Job Boards Search Skill

Search public job boards and live career listings hosted on **[Greenhouse](https://job-boards.greenhouse.io/)** (`job-boards.greenhouse.io` and `boards.greenhouse.io`). Greenhouse is one of the world's most widely adopted Applicant Tracking Systems (ATS) for high-growth tech companies and fintech scale-ups (e.g. Stripe, Figma, Airbnb, Cloudflare, Datadog, Reddit, Canva, Brex, Ramp, Affirm, Coinbase, Plaid, Instacart, etc.).

Zero runtime dependencies, no authentication required for fetching listings — runs directly with `bun`.

## When to use this skill

- Search for software, SDET, and QA roles across premier tech and fintech companies using Greenhouse
- Search a specific company's Greenhouse job board by token (e.g. `--board stripe`, `--board figma`)
- Filter by keywords (`--query "sdet"`), location (`--location "Remote"`, `India`, `San Francisco`), and recency (`--jobage 7`)
- Inspect complete posting details, department listings, and direct application links via `detail <id|url>`

## Commands

### Search Greenhouse job boards

```bash
bun run .agents/skills/greenhouse-search/cli/src/cli.ts search [flags]
```

Query syntax: plain keywords; case-insensitive substring matching across title, department, and description.

Key flags:
- `-b, --board <name>` — Greenhouse board token (e.g. `stripe`, `figma`, `airbnb`) or comma-separated list. Defaults to a curated list of top tech companies.
- `-q, --query <text>` — keyword search across title, departments, offices, and descriptions
- `-l, --location <text>` — location filter (e.g. `remote`, `india`, `san francisco`)
- `--jobage <days>` — maximum posting age in days
- `-n, --limit <n>` — cap total results emitted (default: 20)
- `--format json|table|plain` — default `json`

### Fetch full job detail

```bash
bun run .agents/skills/greenhouse-search/cli/src/cli.ts detail <board/id|url> [--format json|plain]
```

Examples:
```bash
bun run .agents/skills/greenhouse-search/cli/src/cli.ts detail figma/5426468004 --format plain
bun run .agents/skills/greenhouse-search/cli/src/cli.ts detail https://job-boards.greenhouse.io/figma/jobs/5426468004
```

## Usage examples

```bash
# Search for SDET & test roles across curated tech companies on Greenhouse
bun run .agents/skills/greenhouse-search/cli/src/cli.ts search -q "sdet" -l "remote" --format table

# Search Stripe specifically for engineering roles
bun run .agents/skills/greenhouse-search/cli/src/cli.ts search --board stripe -q "engineer" --limit 5

# Search multiple target companies at once
bun run .agents/skills/greenhouse-search/cli/src/cli.ts search --board stripe,figma,datadog -q "quality"

# Inspect full job posting description and apply link
bun run .agents/skills/greenhouse-search/cli/src/cli.ts detail stripe/8172503 --format plain
```

## Output Schema

```json
{
  "meta": {
    "count": 1,
    "totalFound": 25,
    "boardsSearched": 1
  },
  "results": [
    {
      "id": "stripe/8172503",
      "title": "Abuse Research Engineer",
      "company": "Stripe",
      "location": "Remote from the US",
      "date": "2026-09-25",
      "deadline": null,
      "url": "https://job-boards.greenhouse.io/stripe/jobs/8172503",
      "description": "..."
    }
  ]
}
```
