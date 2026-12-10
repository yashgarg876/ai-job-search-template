---
framework_version: 1.0.2
---

# Agent Guidelines: AI Job Search

This workspace is structured to manage job search activities, scraper tools, CVs, cover letters, and interview preparation.

## Thin-Pointer Design (Single Source of Truth)

To prevent duplication and configuration drift across different AI agent frameworks (Google Antigravity, Gemini CLI, Claude Code, Codex, Cursor, etc.), this workspace uses a unified thin-pointer design. All agent runtimes should load the canonical specifications and candidate profiles from the files and directories below:

1. **Personal Candidate Profile:**
   - The candidate profile, contact details, education, and target preferences are defined in [GEMINI.md](GEMINI.md) and the individual profile methodology files under [.claude/skills/job-application-assistant/](.claude/skills/job-application-assistant/) (specifically `01-*.md` etc.).
2. **Canonical Workflow Specifications:**
   - The step-by-step instructions and triggers for tasks (setup, scrape, rank, apply, upskill, interview) are defined in the [.claude/](.claude/) directory (specifically under `.claude/skills/` and `.claude/commands/`).
   - Do not duplicate these rules or specifications. Treat `.claude/` files as the single source of truth.
3. **Google Antigravity Runtime:**
   - Antigravity and Gemini agent instructions, native tool mappings, and workflow triggers are specified in [GEMINI.md](GEMINI.md).
4. **Portal Search & Workflow Skills:**
   - Portal search CLIs and core assistant workflows live under [.agents/skills/](.agents/skills/) in the portable Agent Skills format. Additional community portals can be copied from [community-portals](https://github.com/ai-job-search-dev/community-portals). Antigravity and other agent runtimes discover these automatically; the `/scrape` workflow in [.claude/skills/job-scraper/](.claude/skills/job-scraper/) orchestrates them.

## Communication Style: Caveman Mode (Mandatory)

All agents working in this project MUST operate strictly in **caveman mode**:
- Terse, high-signal, zero fluff.
- Short sentences, fragments acceptable, minimal token usage.
- No conversational filler, pleasantries, or apologies.
- State facts, actions, code changes, and test results directly.
