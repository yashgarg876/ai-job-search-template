#!/usr/bin/env python3
"""Undo the last update to job_scraper/seen_jobs.json from git history."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    cmd = ["git", "log", "-n", "1", "--format=%H %s", "HEAD", "--", "job_scraper/seen_jobs.json"]
    proc = subprocess.run(cmd, capture_output=True, text=True, cwd=str(ROOT))
    if proc.returncode != 0 or not proc.stdout.strip():
        print("No commits touching job_scraper/seen_jobs.json found.", file=sys.stderr)
        sys.exit(1)

    parts = proc.stdout.strip().split(" ", 1)
    commit_hash = parts[0]
    commit_msg = parts[1] if len(parts) > 1 else ""
    print(f"Target commit touching seen_jobs.json: {commit_hash[:7]} ({commit_msg})")

    checkout_cmd = ["git", "checkout", f"{commit_hash}~1", "--", "job_scraper/seen_jobs.json"]
    res = subprocess.run(checkout_cmd, capture_output=True, text=True, cwd=str(ROOT))
    if res.returncode != 0:
        print(f"Failed to restore seen_jobs.json: {res.stderr}", file=sys.stderr)
        sys.exit(1)

    subprocess.run(
        ["git", "checkout", f"{commit_hash}~1", "--", "job_scraper/seen_posts.json"],
        capture_output=True,
        cwd=str(ROOT),
    )

    print(f"Successfully restored job_scraper/seen_jobs.json to state before {commit_hash[:7]}.")


if __name__ == "__main__":
    main()
