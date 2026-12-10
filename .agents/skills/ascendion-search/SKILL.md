---
name: ascendion-search
version: 1.0.0
description: >
  Search live job listings on Ascendion's official careers portal
  (jobs.ascendion.com), powered by Eightfold AI. Covers India (Bangalore,
  Hyderabad, Chennai, Pune, Vadodara), remote, and global positions including
  SDET, QA, automation, data engineering, and software development roles.
  Trigger phrases: ascendion, ascendion jobs, ascendion careers, ascendion sdet,
  ascendion qa, ascendion automation, ascendion india, jobs.ascendion.com,
  ascendion bangalore, ascendion remote.
context: fork
enabled: true
allowed-tools: Bash(bun run .agents/skills/ascendion-search/cli/src/cli.ts *)
---

# Ascendion Job Search Skill

Search open positions directly from **Ascendion's official careers portal** (`jobs.ascendion.com`), powered by Eightfold AI's PCSX API. No API keys or authentication required; runs locally via `bun`.

Ascendion is an AI-first software engineering and digital services company with engineering hubs across India (Bangalore, Hyderabad, Chennai, Pune, Vadodara), and positions in North America, UK/Europe, Philippines, and Singapore.

## When to Use This Skill

- Search for SDET, QA, automation, data engineering, and software roles at Ascendion
- Filter by keywords (`-q "SDET"`, `"QA"`, `"Java"`, `"Python"`, `"Data Engineer"`)
- Filter by location (`-l "Bangalore"`, `"Remote"`, `"Hyderabad"`)
- Filter by work mode (`--work-mode hybrid`, `onsite`, `remote_local`)
- Inspect complete job descriptions and requirements for any posting

## Commands

### Search Jobs

```bash
bun run .agents/skills/ascendion-search/cli/src/cli.ts search [options]
```

Query syntax: plain keywords; case-insensitive substring matching.

Key flags:
- `-q, --query <text>` — keyword search (title, skill, technology).
- `-l, --location <text>` — location filter (e.g. `"Bangalore"`, `"Remote"`, `"Hyderabad"`).
- `--work-mode <mode>` — filter by work mode: `onsite`, `hybrid`, `remote_local`.
- `--jobage <days>` — postings within the last N days.
- `-n, --limit <number>` — maximum results to return (default `20`).
- `--format json|table|plain` — output format (default `json`).

### Fetch Job Detail

```bash
bun run .agents/skills/ascendion-search/cli/src/cli.ts detail <id|url> [--format plain|json]
```

Pass either the numeric position ID (e.g. `1970324837507063`) or the full job URL.

## Usage Examples

```bash
# Search SDET and QA roles
bun run .agents/skills/ascendion-search/cli/src/cli.ts search -q "SDET" --format table

# Search remote positions
bun run .agents/skills/ascendion-search/cli/src/cli.ts search -l "Remote" --format plain

# Search hybrid roles in Bangalore
bun run .agents/skills/ascendion-search/cli/src/cli.ts search -l "Bangalore" --work-mode hybrid

# Output JSON for programmatic pipelines and /scrape integration
bun run .agents/skills/ascendion-search/cli/src/cli.ts search -q "automation" --format json

# Get full job description for a specific position
bun run .agents/skills/ascendion-search/cli/src/cli.ts detail 1970324837507063
```

## Output Formats

| Format | Best for |
|--------|----------|
| `json` | Programmatic use, piping to `/apply` or `/rank` |
| `table` | Quick terminal scanning |
| `plain` | Reading full listings in terminal |
