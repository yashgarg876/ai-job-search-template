---
name: japandev-search
version: 1.0.0
description: >
  Search tech, developer, SDET, and QA jobs in Japan on Japan Dev, including
  postings open to candidates applying from abroad with visa sponsorship.
  Trigger phrases: japan dev, japandev, tech jobs japan, software developer japan,
  QA engineer japan, visa sponsorship japan, english tech jobs tokyo.
context: fork
enabled: true
allowed-tools: Bash(bun run .agents/skills/japandev-search/cli/src/cli.ts *)
---

# Japan Dev Job Search Skill

Search curated tech, software engineering, and QA job listings from **[Japan Dev](https://japan-dev.com)** — the platform for modern software jobs in Japan with high compensation and English-friendly work environments.

Zero runtime dependencies, no authentication required — runs with `bun`.

## When to use this skill

- Search for software engineering, QA, and SDET jobs in Tokyo and across Japan
- Filter for international applicants requiring visa sponsorship (`--applicant-location apply_from_abroad`)
- Filter by keywords (e.g. `qa`, `automation`, `sdet`, `engineer`)
- Fetch full job descriptions, salaries, and requirement breakdowns

## Commands

### Search job listings

```bash
bun run .agents/skills/japandev-search/cli/src/cli.ts search [flags]
```

Query syntax: plain keywords; case-insensitive substring matching.

Key flags:
- `-q, --query <text>` — keyword query across title, company, and tags
- `-l, --applicant-location <loc>` — `apply_from_abroad` or `residents_only`
- `-n, --limit <n>` — cap total results emitted (default: 20)
- `--format json|table|plain` — default `json`

### Fetch full job detail

```bash
bun run .agents/skills/japandev-search/cli/src/cli.ts detail <company/slug|url> [--format json|plain]
```

Example:
```bash
bun run .agents/skills/japandev-search/cli/src/cli.ts detail amptalk/amptalk-qa-engineer-contract-q9y0fd --format plain
```

## Usage examples

```bash
# Search QA & test automation jobs on Japan Dev
bun run .agents/skills/japandev-search/cli/src/cli.ts search -q "qa" --format table

# Search all roles accepting applicants from abroad
bun run .agents/skills/japandev-search/cli/src/cli.ts search -l "apply_from_abroad" --limit 10 --format table

# Full details for a job
bun run .agents/skills/japandev-search/cli/src/cli.ts detail money-forward/money-forward-staff-quality-engineer-workflow-platform-nagoya-w8wrbo --format plain
```

## Output formats

| Format | Best for |
|--------|----------|
| `json` | Default — programmatic use in `/scrape` and `/rank` workflows |
| `table` | Quick human-readable scanning with salary and location |
| `plain` | Reading full descriptions and requirements |
