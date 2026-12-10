---
name: tokyodev-search
version: 1.0.0
description: >
  Search tech, developer, SDET, and QA jobs in Japan on TokyoDev, including
  international postings explicitly open to candidates applying from abroad with
  visa sponsorship. Trigger phrases: tokyodev, jobs in japan, tech jobs tokyo,
  japan visa sponsorship, english developer jobs japan, QA jobs japan, SDET japan.
context: fork
enabled: true
allowed-tools: Bash(bun run .agents/skills/tokyodev-search/cli/src/cli.ts *)
---

# TokyoDev Job Search Skill

Search live tech and QA job listings from **[TokyoDev](https://www.tokyodev.com)** — the curated platform for international software engineers, SDETs, and tech talent in Japan. TokyoDev specifically tracks English-speaking tech roles and flags whether postings accept applicants applying from abroad with full visa sponsorship.

Zero runtime dependencies, no authentication required — runs with `bun`.

## When to use this skill

- Search for software, SDET, and QA roles in Tokyo and across Japan
- Filter for international applicants requiring visa sponsorship (`--applicant-location apply_from_abroad`)
- Filter by category (`--category quality-assurance`, `backend-development`, etc.)
- Inspect full descriptions and requirement breakdowns for Japanese tech companies

## Commands

### Search job listings

```bash
bun run .agents/skills/tokyodev-search/cli/src/cli.ts search [flags]
```

Query syntax: plain keywords; case-insensitive substring matching.

Key flags:
- `-q, --query <text>` — keyword search across title and tags (e.g. `sdet`, `automation`, `java`)
- `-c, --category <name>` — category filter (e.g. `quality-assurance`, `backend-development`, `frontend-development`)
- `-l, --applicant-location <loc>` — applicant location requirement: `apply_from_abroad` (overseas candidates with visa sponsorship) or `japan_residents_only`
- `-s, --salary <min_jpy>` — minimum annual salary in JPY (e.g. `8000000` for ¥8M+)
- `-n, --limit <n>` — cap total results emitted (default: 20)
- `--format json|table|plain` — default `json`

### Fetch full job detail

```bash
bun run .agents/skills/tokyodev-search/cli/src/cli.ts detail <company/slug|url> [--format json|plain]
```

Example:
```bash
bun run .agents/skills/tokyodev-search/cli/src/cli.ts detail paypay-card-corporation/jobs/automation-qa-engineer --format plain
```

## Usage examples

```bash
# Search QA & test automation jobs open to abroad applicants with visa sponsorship
bun run .agents/skills/tokyodev-search/cli/src/cli.ts search -c "quality-assurance" -l "apply_from_abroad" --format table

# Search SDET roles on TokyoDev
bun run .agents/skills/tokyodev-search/cli/src/cli.ts search -q "sdet" --format table

# Full details for a job
bun run .agents/skills/tokyodev-search/cli/src/cli.ts detail moneyforward/jobs/sdet-senior-level-digital-bank_tokyo --format plain
```

## Output formats

| Format | Best for |
|--------|----------|
| `json` | Default — programmatic use in `/scrape` and `/rank` workflows |
| `table` | Quick human-readable scanning with salary and location |
| `plain` | Reading full descriptions and requirements |
