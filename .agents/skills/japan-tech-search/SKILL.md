---
name: japan-tech-search
version: 1.0.0
description: >
  Search live job listings across premier Japanese tech companies and scale-ups
  that hire internationally and provide relocation/visa sponsorship: PayPay,
  Mercari, SmartNews, CADDi, and Rakuten.
  Trigger phrases: japan tech search, paypay jobs, mercari jobs, smartnews jobs,
  caddi jobs, rakuten jobs, japan tech careers, tokyo tech jobs, japan relocation jobs.
context: fork
enabled: true
allowed-tools: Bash(bun run .agents/skills/japan-tech-search/cli/src/cli.ts *)
---

# Japan Tech Direct Careers Search Skill

Search official career portals and live job postings directly from premier Japanese tech scale-ups and global innovators that hire international engineering talent, provide visa sponsorship, and offer relocation support to Tokyo:

1. **PayPay** — Japan's dominant mobile payment service (Greenhouse)
2. **Mercari / Merpay** — Leading e-commerce marketplace and fintech unicorn (Workable)
3. **SmartNews** — Global news discovery and AI platform (Workable)
4. **CADDi** — Global manufacturing technology and AI data platform (Workable)
5. **Rakuten** — Global e-commerce, banking, and telecom conglomerate (Radancy/Phenom official careers portal)

Zero external dependencies outside `bun`.

## When to use this skill

- Search for SDET, QA Automation, and Software Engineering positions across PayPay, Mercari, SmartNews, CADDi, and Rakuten
- Filter by specific company (`-c paypay`, `-c mercari,rakuten`, or all 5 by default)
- Filter by keyword (`-q "sdet"`), location (`-l "tokyo"`), and age (`--jobage 7`)
- Inspect complete posting details and apply URLs via `detail <id|url>`

## Commands

### Search Japanese Tech Portals

```bash
bun run .agents/skills/japan-tech-search/cli/src/cli.ts search [flags]
```

Query syntax: plain keywords; case-insensitive substring matching across title and description.

Key flags:
- `-c, --company <name>` — Target companies: `paypay`, `mercari`, `smartnews`, `caddi`, `rakuten`, or comma-separated list. Default: all 5 companies.
- `-q, --query <text>` — Filter by title or keywords (e.g. `sdet`, `qa`, `automation`, `java`)
- `-l, --location <text>` — Filter by location (e.g. `tokyo`, `hybrid`, `remote`)
- `--jobage <days>` — Maximum posting age in days
- `-n, --limit <n>` — Maximum total results emitted (default: 30)
- `--format json|table|plain` — Output format (default: `json`)

### Inspect Job Details

```bash
bun run .agents/skills/japan-tech-search/cli/src/cli.ts detail <id|url> [--format json|plain]
```

## Usage Examples

```bash
# Search for SDET & QA automation roles across all 5 Japanese tech giants
bun run .agents/skills/japan-tech-search/cli/src/cli.ts search -q "qa" --format table

# Search PayPay and Rakuten specifically for SDET / test roles
bun run .agents/skills/japan-tech-search/cli/src/cli.ts search -c paypay,rakuten -q "automation"

# Search Mercari for engineering opportunities
bun run .agents/skills/japan-tech-search/cli/src/cli.ts search -c mercari -q "sdet"

# Inspect full job posting description and application link
bun run .agents/skills/japan-tech-search/cli/src/cli.ts detail https://job-boards.greenhouse.io/paypay/jobs/4090172004
```
