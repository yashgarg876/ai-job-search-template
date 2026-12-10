---
name: michaelpage-jp-search
version: 1.0.0
description: >
  Search live IT, software developer, SDET, and QA automation job listings directly
  on Michael Page Japan's official portal (michaelpage.co.jp). Covers Tokyo,
  Yokohama, Osaka, and hybrid/remote positions across Japan. Trigger phrases:
  michael page japan, michaelpage japan, michael page tokyo, michaelpage jp, search michael page japan,
  michael page qa, michael page sdet, michael page jobs, マイケルペイジ, マイケル・ペイジ 求人.
context: fork
allowed-tools: Bash(bun run .agents/skills/michaelpage-jp-search/cli/src/cli.ts *)
---

# Michael Page Japan Job Search Skill

Search open IT, QA, SDET, and software engineering positions directly from **Michael Page Japan's official portal** (`michaelpage.co.jp`). No API keys or authentication required; runs locally via `bun`.

> ⚠️ **Personal use only**: Query volume must remain low and respectful of Michael Page Japan's public services. Automated bulk crawling or commercial use is prohibited.

## When to Use This Skill

- Search for QA, SDET, test automation engineer, and developer jobs on Michael Page Japan
- Filter by keywords (`QA`, `SDET`, `Automation`, `Java`, `Selenium`)
- Filter by location (`Tokyo`, `Osaka`, `Kanagawa`, `Remote`)
- Inspect complete job descriptions, requirements, and salary brackets for any posting

## Commands

### Search Jobs

```bash
bun run .agents/skills/michaelpage-jp-search/cli/src/cli.ts search [options]
```

Query syntax: plain keywords; case-insensitive substring matching.

Key flags:
- `-q, --query <text>` — keyword search (title, skill, technology).
- `-l, --location <text>` — location filter (e.g. `"Tokyo"`, `"Osaka"`).
- `--jobage <days>` — postings within the last N days.
- `--page <number>` — page number (default `1`).
- `-n, --limit <number>` — maximum results to return (default `20`).
- `--format json|table|plain` — output format (default `json`).

### Fetch Job Detail

```bash
bun run .agents/skills/michaelpage-jp-search/cli/src/cli.ts detail <id|url> [--format plain|json]
```

Pass either the job reference ID (e.g. `jn-052026-7018552`) or the full job detail URL.

## Usage Examples

```bash
# Search QA and SDET opportunities in Tokyo
bun run .agents/skills/michaelpage-jp-search/cli/src/cli.ts search -q "QA" -l "Tokyo" --format table

# Search all automation roles as formatted text
bun run .agents/skills/michaelpage-jp-search/cli/src/cli.ts search -q "Automation" --format plain

# Output JSON for programmatic pipelines and /scrape integration
bun run .agents/skills/michaelpage-jp-search/cli/src/cli.ts search -q "SDET" --format json
```

