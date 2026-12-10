---
name: amazon-search
version: 1.0.0
description: Search live job listings across Amazon and AWS worldwide on official Amazon Jobs portal (amazon.jobs). Covers SDET, QA, automation, and software engineering roles.
compatibility: Requires bun >= 1.0.0
allowed-tools:
  - Bash(bun run .agents/skills/amazon-search/cli/src/cli.ts:*)
---

# Amazon Jobs Search Skill

Search open roles across Amazon, AWS, Prime Video, Devices, and subsidiary engineering teams on **Amazon's official careers portal** (`amazon.jobs`).

No authentication or API key required; queries Amazon's public careers API with zero external dependencies via `bun`.

## When to use this skill

- Search for SDET, Quality Assurance Engineer (QAE), and test automation openings at Amazon worldwide
- Filter by keywords (`SDET`, `Quality Assurance`, `Automation`, `Java`, `Selenium`)
- Filter by location (`India`, `Bengaluru`, `Remote`, `Europe`, `Japan`)
- Filter by posting recency (`--jobage 7`)
- Inspect full job descriptions, basic and preferred qualifications, and direct application links via `detail <id|url>`

## Commands

### Search Jobs

```bash
bun run .agents/skills/amazon-search/cli/src/cli.ts search [options]
```

Query syntax: plain keywords; case-insensitive substring matching.

Key flags:
- `-q, --query <text>` — keyword search (title, skill, technology).
- `-l, --location <text>` — location filter (e.g. `"India"`, `"Remote"`, `"Bengaluru"`, `"Europe"`, `"Japan"`).
- `--jobage <days>` — postings within the last N days.
- `-n, --limit <number>` — maximum results to return (default `20`).
- `--format json|table|plain` — output format (default `json`).

### Fetch Job Detail

```bash
bun run .agents/skills/amazon-search/cli/src/cli.ts detail <id|url> [--format plain|json]
```

Pass either the numeric position ID (e.g. `10607561`) or the full job URL.

## Usage Examples

```bash
# Search SDET and QAE roles in India
bun run .agents/skills/amazon-search/cli/src/cli.ts search -q "SDET" -l "India" --format table

# Search remote / virtual QA positions
bun run .agents/skills/amazon-search/cli/src/cli.ts search -q "Quality Assurance" -l "Remote" --format plain

# Output JSON for programmatic pipelines and /scrape integration
bun run .agents/skills/amazon-search/cli/src/cli.ts search -q "SDET" -l "India" --format json

# Get full job description for a specific Amazon position
bun run .agents/skills/amazon-search/cli/src/cli.ts detail 10607561 --format plain
```
