# Greenhouse Job Boards CLI

CLI tool for searching company job boards hosted on https://job-boards.greenhouse.io/ and https://boards.greenhouse.io/.

## Requirements
- `bun` runtime (v1.0+)

## Quick Start

```bash
cd .agents/skills/greenhouse-search/cli
bun install
bun run src/cli.ts search -q "sdet" --format table
```

## Running Tests & Typechecks

```bash
bun test
bun run typecheck
```
