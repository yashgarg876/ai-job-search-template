# Agent & Quickstart Setup Guide

Clean template branch ready for onboarding. Follow these steps (or paste the **Agent Prompt** below into Google Antigravity / Claude Code / Gemini CLI / Codex) to install dependencies, configure your profile, and run the job scraper & daily digest smoothly.

---

## One-Shot Prompt for Your AI Agent

Paste this directly to your coding agent after opening the repository:

> Read `AGENT_SETUP.md`, `.claude/commands/setup.md`, and `GEMINI.md`.
> Walk me through onboarding step-by-step and present all options clearly before changing anything:
> 1. **Dependencies:** Install portal CLI dependencies (`python3 tools/install_portal_clis.py --with-tests`) and Python packages (`pip install google-genai pyyaml`).
> 2. **Profile Onboarding (`/setup`):** Present all 3 paths (Path A: `documents/` folder, Path B: single CV file/paste, Path C: interactive interview) and populate `GEMINI.md`, `.claude/skills/job-application-assistant/*.md`, `.claude/skills/job-scraper/search-queries.md`, `cv/main_example.tex`, and `cover_letters/cover_example.tex`.
> 3. **Daily Digest Customization:** Ask if I want to update `tools/daily_digest.py` (`run_all_searches()` queries and `assess_fit()` / `enrich_jobs_with_llm()` role & experience rules) to match my target roles and locations.
> 4. **API Keys & Email Automation:** Ask if I want to configure `.env` (`GEMINI_API_KEY`, `GMAIL_USER`, `GMAIL_APP_PASSWORD`, optional `LINKEDIN_LI_AT`) for local runs and/or GitHub Actions secrets for scheduled daily emails.
> 5. **Verify:** Run `python3 tools/security_guards.py`, `python3 -m unittest discover -s tests -p "test_*.py"`, and a local dry-run (`python3 tools/daily_digest.py --dry-run --jobage 1`).

---

## Manual / Step-by-Step Setup

### 1. Prerequisites
- **Python 3.11+** (`python3 --version`)
- **Bun** (`bun --version`) — required for all portal search CLIs under `.agents/skills/*-search/`
  - Install on macOS/Linux: `curl -fsSL https://bun.sh/install | bash`
- **LaTeX (optional, for `/apply` CV & cover letter PDFs)**: `lualatex` and `xelatex` (TeX Live / MacTeX / TinyTeX)

### 2. Install Dependencies
```bash
# Install Node/Bun dependencies for every portal CLI
python3 tools/install_portal_clis.py --with-tests

# Install Python runtime dependencies
pip install google-genai pyyaml
```

### 3. Configure Environment Variables (`.env`)
Create a `.env` file in the repo root (`.env` is gitignored):
```bash
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-3.8-flash
GMAIL_USER=your_email@gmail.com
GMAIL_APP_PASSWORD=your_16_char_gmail_app_password
# Optional (for higher LinkedIn rate limits):
LINKEDIN_LI_AT=your_linkedin_li_at_cookie
```

### 4. Onboard Your Profile (`/setup`)
Run `/setup` in your AI agent and either:
- Drop your CV/LinkedIn PDFs into `documents/` (Path A / B), or
- Answer the interactive onboarding interview (Path C).

This populates:
- `GEMINI.md` (primary agent instructions & profile)
- `.claude/skills/job-application-assistant/01-candidate-profile.md` .. `07-interview-prep.md`
- `.claude/skills/job-scraper/search-queries.md`
- `cv/main_example.tex` and `cover_letters/cover_example.tex`

> **Note on `tools/daily_digest.py`:** The automated daily digest reads your profile dynamically from `01-candidate-profile.md` / `GEMINI.md`. Update the search query list inside `run_all_searches()` in `tools/daily_digest.py` to match your own target job titles and locations (or ask your agent to sync `run_all_searches()` with `.claude/skills/job-scraper/search-queries.md`).

### 5. Verify & Run Locally
```bash
# 1. Verify security guards & unit tests
python3 tools/security_guards.py
python3 -m unittest discover -s tests -p "test_*.py"

# 2. Test a single portal CLI
bun run .agents/skills/linkedin-search/cli/src/cli.ts search -q "Software Engineer" -l "Remote" --jobage 1 --limit 10 --format table

# 3. Run the daily digest pipeline locally (no email sent)
python3 tools/daily_digest.py --dry-run --jobage 1
```
Generated reports are saved in `reports/daily-job-digest-latest.html` and `reports/daily_job_digest_YYYY-MM-DD.md`.

### 6. Automated Daily Digest via GitHub Actions
In your GitHub repository **Settings → Secrets and variables → Actions**, add:
- `GEMINI_API_KEY`
- `GMAIL_USER`
- `GMAIL_APP_PASSWORD`
- `LINKEDIN_LI_AT` *(optional)*

Then trigger **Daily SDET & QA Job Digest** (`.github/workflows/daily-job-digest.yml`) manually via **Run workflow** or let the daily schedule run automatically.
