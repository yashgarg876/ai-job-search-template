---
name: relocateme-search
version: 1.0.0
description: >
  Search curated international tech jobs that offer verified relocation packages
  and visa sponsorship on Relocate.me.
  Trigger phrases: relocate.me, relocate me, relocateme, international tech jobs,
  tech jobs relocation, visa sponsorship jobs, relocate to europe, relocate to japan.
context: fork
enabled: true
allowed-tools: Bash(bun run .agents/skills/relocateme-search/cli/src/cli.ts *)
---

# Relocate.me International Job Search Skill

Search curated, relocation-friendly software engineering, SDET, and QA automation roles on [Relocate.me](https://relocate.me). Every job published on Relocate.me includes verified employer-backed visa sponsorship and relocation support packages (flight tickets, housing assistance, visa processing).

Zero external runtime dependencies outside `bun`.

## When to use this skill

- Search for SDET, QA automation, software engineering, and tech roles that explicitly sponsor international relocation
- Filter by keyword (`-q "QA"` or `-q "SDET"`), country (`-c "Germany"`, `-c "Japan"`, `-c "Netherlands"`), or city (`-l "Tokyo"`, `-l "Berlin"`)
- Enforce posting recency windows with `--jobage <days>` (default: 1 day / 24 hours, pass `--jobage 0` for all historical postings)
- Inspect complete job details, employer relocation perks, and direct ATS application links with `detail <id|url>`

## Commands

### Search International Relocation Jobs

```bash
bun run .agents/skills/relocateme-search/cli/src/cli.ts search [flags]
```

Query syntax: plain keywords; case-insensitive substring matching.

Key flags:
- `-q, --query <text>` — Filter by title, skill, or keyword (e.g. `QA`, `SDET`, `Automation`)
- `-c, --country <name>` — Filter by destination country (e.g. `Japan`, `Germany`, `Netherlands`)
- `-l, --location <text>` — Filter by city or location (e.g. `Tokyo`, `Berlin`, `Amsterdam`)
- `--jobage <days>` — Maximum posting age in days (default: `1` day / 24 hours, `0` for all)
- `-n, --limit <n>` — Maximum total results emitted (default: `30`)
- `--format json|table|plain` — Output format (default: `json`)

### Inspect Job Details & Relocation Package

```bash
bun run .agents/skills/relocateme-search/cli/src/cli.ts detail <id|url> [--format json|plain]
```

## Usage Examples

```bash
# Search for active QA automation roles across all countries (last 24 hours)
bun run .agents/skills/relocateme-search/cli/src/cli.ts search -q "QA"

# Search all active QA & SDET positions with relocation (no age limit)
bun run .agents/skills/relocateme-search/cli/src/cli.ts search -q "QA" --jobage 0 --format table

# Search for engineering roles specifically offering relocation to Japan
bun run .agents/skills/relocateme-search/cli/src/cli.ts search -c "Japan" -q "Automation" --jobage 0

# Inspect full job description, relocation perks, and direct apply link
bun run .agents/skills/relocateme-search/cli/src/cli.ts detail japan/tokyo/paypay-card/automation-qa-engineer-10182 --format json
```
