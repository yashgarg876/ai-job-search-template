---
name: teksystems-jp-search
version: 1.0.0
description: >
  Search live IT, software developer, SDET, and QA automation job listings directly
  on TEKsystems' official Japan portal (jobs.en-jp.teksystems.com). Covers Tokyo,
  Osaka, Kanagawa, and remote/hybrid positions in Japan. Trigger phrases:
  teksystems japan, teksystems tokyo, teksystems official website japan, search teksystems japan,
  teksystems jobs japan, teksystems careers japan, teksystems sdet japan, teksystems qa japan,
  teksystems 採用, teksystems 求人.
context: fork
allowed-tools: Bash(bun run .agents/skills/teksystems-jp-search/cli/src/cli.ts *)
---

# TEKsystems Japan Job Search Skill

Search open IT, QA, SDET, and software engineering positions directly from **TEKsystems Japan's official portal** (`jobs.en-jp.teksystems.com`). No API keys or authentication required; runs locally via `bun`.

## When to Use This Skill

- Search for QA, SDET, automation engineer, and developer jobs at TEKsystems Japan
- Filter by keywords (`QA`, `SDET`, `Playwright`, `Java`, `Automation`)
- Filter by location (`Tokyo`, `Osaka`, `Remote`)
- Inspect complete job descriptions and requirements for any posting on the portal

## Commands

### Search Jobs

```bash
bun run .agents/skills/teksystems-jp-search/cli/src/cli.ts search [options]
```

Query syntax: plain keywords; case-insensitive substring matching.

Key flags:
- `-q, --query <text>` — keyword search (title, skill, technology).
- `-l, --location <text>` — location filter (e.g. `"Tokyo"`, `"Osaka"`, `"Remote"`).
- `--jobage <days>` — postings within the last N days.
- `--page <number>` — page number (default `1`).
- `-n, --limit <number>` — maximum results to return (default `20`).
- `--format json|table|plain` — output format (default `json`).

### Fetch Job Detail

```bash
bun run .agents/skills/teksystems-jp-search/cli/src/cli.ts detail <id|url> [--format plain|json]
```

Pass either the job UUID (e.g. `b4d7c091-c949-11f1-ab76-02420a6c7775`) or the full job URL.

## Usage Examples

```bash
# Search QA and SDET opportunities in Tokyo
bun run .agents/skills/teksystems-jp-search/cli/src/cli.ts search -q "QA" -l "Tokyo" --format table

# Search all automation roles as formatted text
bun run .agents/skills/teksystems-jp-search/cli/src/cli.ts search -q "Automation" --format plain

# Output JSON for programmatic pipelines and /scrape integration
bun run .agents/skills/teksystems-jp-search/cli/src/cli.ts search -q "SDET" --format json

# Get full job description for a specific position
bun run .agents/skills/teksystems-jp-search/cli/src/cli.ts detail b4d7c091-c949-11f1-ab76-02420a6c7775
```

## Output Formats

| Format | Best for |
|--------|----------|
| `json` | Programmatic use, piping to `/apply` or `/rank` |
| `table` | Quick terminal scanning |
| `plain` | Reading full listings in terminal |
