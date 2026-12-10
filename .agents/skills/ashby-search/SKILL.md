---
name: ashby-search
description: Search job boards and postings hosted on Ashby (jobs.ashbyhq.com) for premier tech scaleups. Covers SDET, QA, automation, and software engineering roles.
compatibility: Requires bun >= 1.0.0
metadata:
  version: 1.0.0
  author: Community
allowed-tools:
  - Bash(bun run .agents/skills/ashby-search/cli/src/cli.ts:*)
---

# Ashby Job Search

Search job listings across premier technology companies and startups using Ashby (`jobs.ashbyhq.com`).

## Capabilities

1. **Search (`search`)**: Query active postings across curated tech scaleups (Air Apps, Linear, Sentry, Deel, Synthesia, Notion, Perplexity, Cursor, Anthropic, Ramp) or specific company boards.
2. **Detail (`detail`)**: Retrieve complete job descriptions, requirements, and direct application links using Ashby job URLs or `<board>/<id>`.

## Usage

```bash
# Search for QA and SDET positions
bun run .agents/skills/ashby-search/cli/src/cli.ts search -q "QA" --format json

# Search specific company boards
bun run .agents/skills/ashby-search/cli/src/cli.ts search --board airapps,linear -q "Engineer"

# Fetch posting details
bun run .agents/skills/ashby-search/cli/src/cli.ts detail "https://jobs.ashbyhq.com/airapps/5ad3a417-77f2-42dc-b55c-39d9820f29f6"
```

Query syntax: plain keywords; case-insensitive substring matching across title and department.

