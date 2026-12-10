# michaelpage-jp-cli

CLI for searching live IT, software developer, and QA automation positions on Michael Page Japan (`michaelpage.co.jp`).

## Installation

Zero runtime dependencies. Install dev types for development:

```bash
cd .agents/skills/michaelpage-jp-search/cli
bun install
```

## Usage

```bash
# Search
bun run src/cli.ts search -q "QA" -l "Tokyo" --format table

# Detail
bun run src/cli.ts detail jn-052026-7018552 --format plain
```

