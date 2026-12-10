#!/usr/bin/env python3
"""Daily Job Digest Generator and Email Dispatcher.

Runs daily (or on demand), queries installed portal CLIs for postings from the
last 24 hours (--jobage 1), deduplicates against seen_jobs.json, assesses fit,
and sends a formatted HTML digest email to the candidate.
"""

import argparse
import concurrent.futures
import email.mime.multipart
import email.mime.text
import json
import os
import re
import smtplib
import subprocess
import sys
import threading
import time
import urllib.parse
from datetime import datetime, timezone, timedelta
from pathlib import Path

# Force line-buffering on stdout and stderr so progress streams immediately in CI
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(line_buffering=True)
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(line_buffering=True)

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tools.job_key import make_key
from tools.linkedin_posts import find_linkedin_post_opportunities
from tools.company_visa_lookup import lookup_company_visa_policy

try:
    from google import genai
    from google.genai import types
    HAS_GENAI = True
except ImportError:
    HAS_GENAI = False

SEEN_PATH = ROOT / "job_scraper" / "seen_jobs.json"
TRACKER_PATH = ROOT / "job_search_tracker.csv"
REPORTS_DIR = ROOT / "reports"

def load_candidate_profile(root_dir: Path = ROOT) -> str:
    """Read candidate profile directly from canonical workspace markdown."""
    profile_file = root_dir / ".claude" / "skills" / "job-application-assistant" / "01-candidate-profile.md"
    if profile_file.is_file():
        return profile_file.read_text(encoding="utf-8").strip()
    gemini_file = root_dir / "GEMINI.md"
    if gemini_file.is_file():
        return gemini_file.read_text(encoding="utf-8").strip()
    return ""


def get_candidate_identity(root_dir: Path = ROOT) -> tuple[str, str]:
    """Extract candidate name and email dynamically from canonical profile markdown."""
    profile_text = load_candidate_profile(root_dir)
    name = "Candidate"
    email = os.environ.get("GMAIL_USER", "")

    m_name = re.search(r"\bName:\s*\*?\*?\s*([^\n\r*]+)", profile_text, re.IGNORECASE)
    if m_name:
        name = m_name.group(1).strip()

    m_email = re.search(r"\bEmail:\s*\*?\*?\s*([a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+)", profile_text, re.IGNORECASE)
    if m_email:
        email = m_email.group(1).strip()

    return name, email


CANDIDATE_NAME, DEFAULT_EMAIL = get_candidate_identity(ROOT)
ENABLE_LINKEDIN_POSTS = False  # Disabled per user request; code preserved for later activation

# Profile summary read directly from disk
CANDIDATE_PROFILE_SUMMARY = load_candidate_profile(ROOT)


_orig_print = print
_start_perf_time = time.time()
_last_line_ended_with_newline = True
_print_lock = threading.Lock()


def print_ts(*args, **kwargs):
    """Print with ISO-like UTC/local timestamp prefix and elapsed seconds (thread-safe)."""
    global _last_line_ended_with_newline
    end = kwargs.get("end", "\n")

    with _print_lock:
        if not _last_line_ended_with_newline:
            _orig_print(*args, **kwargs)
            _last_line_ended_with_newline = (end == "\n")
            return

        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        elapsed = time.time() - _start_perf_time
        ts_prefix = f"[{now_str} | +{elapsed:6.1f}s]"

        if args:
            first_arg = f"{ts_prefix} {args[0]}"
            new_args = (first_arg,) + args[1:]
        else:
            new_args = (ts_prefix,)

        _orig_print(*new_args, **kwargs)
        _last_line_ended_with_newline = (end == "\n")


print = print_ts



def run_cmd(cmd: str, timeout: int = 60) -> tuple[int, str, str]:
    try:
        res = subprocess.run(
            cmd,
            shell=True,
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=str(ROOT)
        )
        return res.returncode, res.stdout, res.stderr
    except subprocess.TimeoutExpired:
        return -1, "", "Timeout"
    except Exception as e:
        return -1, "", str(e)


def normalize_company(name: str) -> str:
    """Normalize company name to deduplicate cross-listed postings across boards."""
    if not name:
        return ""
    c = name.lower().strip()
    c = re.sub(
        r"\b(inc|incorporated|llc|ltd|limited|pvt|pvt\s+ltd|private\s+limited|technologies|technology|corp|corporation|group|gmbh|aps|a/s)\b\.?",
        "",
        c,
    )
    c = re.sub(r"[^a-z0-9]", "", c)
    return c.strip()


def normalize_title(title: str) -> str:
    """Normalize job title for fuzzy matching across portals."""
    if not title:
        return ""
    t = title.lower().strip()
    t = t.replace("software development engineer in test", "sdet")
    t = t.replace("software engineer in test", "sdet")
    t = t.replace("quality assurance", "qa")
    t = t.replace("quality engineer", "qa engineer")
    t = re.sub(r"[\(\[\{].*?[\)\]\}]", "", t)  # strip bracketed locations/tags
    t = re.sub(r"[^a-z0-9]", "", t)
    return t.strip()


def clean_url(url: str) -> str:
    """Strip tracking / campaign query parameters so matching URLs dedup."""
    if not url:
        return ""
    return url.split("?")[0].rstrip("/").lower()


def prune_old_seen_jobs(seen_entries: dict, max_age_days: int = 7) -> tuple[dict, int]:
    """Remove entries older than max_age_days from seen_entries to keep file size bounded."""
    now = datetime.now()
    cutoff = now - timedelta(days=max_age_days)
    pruned = {}
    removed = 0
    for k, v in seen_entries.items():
        if not isinstance(v, dict):
            continue
        date_str = v.get("first_seen") or v.get("posted_date")
        if date_str:
            try:
                dt = datetime.strptime(str(date_str)[:10], "%Y-%m-%d")
                if dt < cutoff:
                    removed += 1
                    continue
            except Exception:
                pass
        pruned[k] = v
    return pruned, removed


def load_seen_and_tracker() -> tuple[dict, set, set, set, set]:
    print(f"Loading persistent database from {SEEN_PATH}...", flush=True)
    seen_entries = {}
    if SEEN_PATH.exists():
        try:
            doc = json.loads(SEEN_PATH.read_text(encoding="utf-8"))
            seen_entries = doc.get("seen", doc)
        except Exception:
            seen_entries = {}

    seen_entries, pruned_count = prune_old_seen_jobs(seen_entries, max_age_days=7)
    if pruned_count > 0:
        print(f"Pruned {pruned_count} historical entries older than 7 days from active seen state.", flush=True)

    existing_urls = set()
    existing_companies_titles = set()
    existing_norm_pairs = set()

    for k, v in seen_entries.items():
        if isinstance(v, dict):
            url = v.get("url")
            if url:
                existing_urls.add(url.strip())
                existing_urls.add(clean_url(url))
            c = (v.get("company") or "").lower().strip()
            t = (v.get("title") or "").lower().strip()
            if c and t:
                existing_companies_titles.add((c, t))
                existing_norm_pairs.add((normalize_company(c), normalize_title(t)))

    tracker_companies_roles = set()
    tracker_norm_pairs = set()
    if TRACKER_PATH.exists():
        import csv
        with open(TRACKER_PATH, newline='', encoding='utf-8') as f:
            reader = csv.reader(f)
            for row in reader:
                if len(row) >= 2:
                    c = row[0].lower().strip()
                    t = row[1].lower().strip()
                    tracker_companies_roles.add((c, t))
                    tracker_norm_pairs.add((normalize_company(c), normalize_title(t)))

    return seen_entries, existing_urls, existing_companies_titles, existing_norm_pairs, tracker_norm_pairs


WORD_TO_NUM: dict[str, int] = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4,
    "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
    "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13,
    "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17,
    "eighteen": 18, "nineteen": 19, "twenty": 20,
}

KANJI_TO_NUM: dict[str, int] = {
    "一": 1, "二": 2, "三": 3, "四": 4, "五": 5,
    "六": 6, "七": 7, "八": 8, "九": 9, "十": 10,
}


def is_posting_too_old(date_str: str | None, max_days: int = 1) -> bool:
    """Return True if posting date is confirmed to be older than max_days."""
    if not date_str or max_days <= 0:
        return False
    val = date_str.strip().lower()

    # Relative date strings e.g. "2 days ago", "1 week ago", "30+ days ago"
    rel_m = re.search(r"(\d+)\+?\s*(day|week|month|year)s?\s*ago", val)
    if rel_m:
        num = int(rel_m.group(1))
        unit = rel_m.group(2)
        days = num if unit == "day" else (num * 7 if unit == "week" else (num * 30 if unit == "month" else num * 365))
        if days > max_days:
            return True

    # Parse YYYY-MM-DD or ISO timestamp
    date_match = re.search(r"(\d{4}-\d{2}-\d{2})", val)
    if date_match:
        try:
            dt = datetime.strptime(date_match.group(1), "%Y-%m-%d").replace(tzinfo=timezone.utc)
            now = datetime.now(timezone.utc)
            age_days = (now - dt).total_seconds() / 86400.0
            # Grace window: max_days + 0.75 days to account for international timezone differences
            if age_days > (max_days + 0.75):
                return True
        except Exception:
            pass

    return False


def normalize_experience_text(text: str) -> str:
    """Normalize years of experience expressed in words, kanji, or parenthesized variants to digits."""
    # Handle "6 (six)" -> "6" and "six (6)" -> "6"
    text = re.sub(r"\b([0-9]{1,2})\s*\([a-zA-Z]+\)", r"\1", text)
    text = re.sub(r"\b([a-zA-Z]+)\s*\(([0-9]{1,2})\)", r"\2", text)

    # Convert number words to digits
    for word, num in WORD_TO_NUM.items():
        text = re.sub(r"\b" + word + r"\b", str(num), text)

    # Convert Japanese kanji numerals before 年
    for kanji, digit in KANJI_TO_NUM.items():
        text = re.sub(kanji + r"(?=\s*年)", str(digit), text)

    return text


def check_experience_fit(title: str, description: str, tags: list[str]) -> tuple[bool, str]:
    """Reject roles requiring > 5 years of experience (capped at 5) or high seniority leadership (3-5 years welcomed)."""
    t_lower = title.lower()
    tag_str = " ".join(tags)
    combined_raw = f"{t_lower} {description} {tag_str}".lower()
    combined = normalize_experience_text(combined_raw)

    # 1. High seniority titles that typically require 6-8+ years of experience
    senior_titles = [
        "principal", "staff", "architect", "director", "vp",
        "head of", "engineering manager", "general manager",
        "sdet iv", "sdet 4", "qa iv", "qa 4"
    ]
    for st in senior_titles:
        if re.search(r"\b" + re.escape(st) + r"\b", t_lower):
            return False, f"Seniority title exceeds profile ({st})"

    # 2. Explicit range experience requirements: e.g. 6-10 years, 7 to 9 years
    range_patterns = [
        r"(?:minimum|at\s+least|requires?|requiring|with|over|above|more\s+than)?(?:\s+of)?\s*([0-9]{1,2})\s*(?:-|–|—|\s+to\s+)\s*([0-9]{1,2})\s*(?:years?|yrs?)"
    ]
    for pat in range_patterns:
        for match in re.finditer(pat, combined):
            try:
                min_years = int(match.group(1))
                if min_years > 5:
                    return False, f"Requires {min_years}+ years experience"
            except (ValueError, TypeError):
                pass

    # 3. Explicit standalone experience requirements: 6+ years, 7 years experience, over 5 years, etc.
    # Lookbehind ensures numbers preceded by a range delimiter (e.g. 3-5 or 3 to 5) are not matched as standalone.
    standalone_patterns = [
        r"(?:minimum|at\s+least|requires?|requiring|with)(?:\s+of)?\s+([0-9]{1,2})\+?\s*(?:years?|yrs?)",
        r"(?<![-–—\d])(?<!\bto\s)\b([0-9]{1,2})\s*(?:\+|plus|\s+or\s+more)?\s*(?:years?|yrs?)(?:\s+of)?(?:\s+[\w\-]+){0,4}\s+(?:experience|exp)",
        r"(?:overall|total|relevant)?\s*experience\s*(?::|of|\s+required\s+is)?\s*([0-9]{1,2})\s*(?:\+|plus|\s+or\s+more)?\s*(?:years?|yrs?)",
        r"(?<![-–—\d])(?<!\bto\s)\b([6-9]|[1-9][0-9])\s*(?:\+|plus|\s+or\s+more)\s*(?:years?|yrs?)\b",
    ]

    for pat in standalone_patterns:
        for match in re.finditer(pat, combined):
            val_str = match.group(1)
            try:
                min_years = int(val_str)
                if min_years > 5:
                    return False, f"Requires {min_years}+ years experience"
            except (ValueError, TypeError):
                pass

    # Strictly reject "over 5 years", "more than 5 years", "above 5 years"
    strictly_over_patterns = [
        r"(?:over|above|more\s+than)\s+([5-9]|[1-9][0-9])\s*(?:years?|yrs?)",
    ]
    for pat in strictly_over_patterns:
        for match in re.finditer(pat, combined):
            try:
                val = int(match.group(1))
                if val >= 5:
                    return False, f"Requires more than {val} years experience"
            except (ValueError, TypeError):
                pass

    # 4. Japanese experience patterns (e.g. 7年以上の経験, 6〜8年, 実務経験6年以上)
    japanese_experience_patterns = [
        # 7年以上の経験, 7年以上, 7年+
        r"([0-9]{1,2})\s*年\s*(?:以上|\+|プラス)",
        # 実務経験7年, 経験7年
        r"(?:実務)?経験\s*([0-9]{1,2})\s*年",
        # 7年の実務経験, 7年の経験
        r"([0-9]{1,2})\s*年\s*の(?:実務)?経験",
        # Range: 6〜8年, 6-10年
        r"([0-9]{1,2})\s*年?\s*(?:[-–—~～〜]|\s*から\s*)\s*([0-9]{1,2})\s*年",
    ]
    for pat in japanese_experience_patterns:
        for match in re.finditer(pat, combined):
            try:
                min_years = int(match.group(1))
                if min_years > 5:
                    return False, f"Requires {min_years}+ years experience"
            except (ValueError, TypeError):
                pass

    return True, ""


def is_predominantly_japanese(text: str) -> bool:
    """Detect if text is predominantly Japanese or contains substantial Japanese text.

    Returns True if:
    1. Text contains >= 30 Japanese characters (hiragana, katakana, kanji).
    2. Or text has >= 10 non-whitespace characters and > 25% are Japanese characters.
    """
    if not text:
        return False
    jp_chars = re.findall(r"[\u3040-\u309f\u30a0-\u30ff\u4e00-\u9fff]", text)
    count = len(jp_chars)
    if count >= 30:
        return True
    non_ws = re.sub(r"\s+", "", text)
    if len(non_ws) >= 10 and (count / len(non_ws)) > 0.25:
        return True
    return False


def check_japanese_language_fit(title: str, description: str, tags: list[str]) -> tuple[bool, str]:
    """Check Japanese language requirement: candidate has basic/beginner proficiency.

    Rejects roles requiring intermediate, business, fluent, native, advanced, or JLPT N1-N3 Japanese.
    Rejects roles where the job description or title is predominantly written in Japanese.
    Accepts roles with no Japanese requirement (English only) or basic/conversational/beginner Japanese.
    """
    tag_str = " ".join(tags)
    combined = f"{title} {description} {tag_str}"
    c_lower = combined.lower()

    # 0. Check if title or description is predominantly written in Japanese
    if is_predominantly_japanese(description):
        return False, "Job description is predominantly written in Japanese"
    if is_predominantly_japanese(title):
        return False, f"Job title is predominantly written in Japanese: {title[:40]}"

    # 1. LinkedIn language metadata tags (e.g. "Japanese (総合 - 3 - 上級)", "Japanese (Professional working proficiency)")
    linkedin_non_basic = [
        r"japanese\s*\(.*?(?:上級|中級|native|bilingual|professional|full professional|advanced|intermediate).*?\)",
        r"日本語\s*\(.*?(?:上級|中級).*?\)",
    ]
    for pat in linkedin_non_basic:
        m = re.search(pat, combined, re.IGNORECASE)
        if m:
            return False, f"Requires non-basic Japanese: {m.group(0)}"

    # 2. Japanese phrase patterns requiring business/fluent/advanced/native Japanese
    jp_phrases = [
        r"ビジネスレベルの(?:英語力および)?日本語力",
        r"ビジネスレベルの日本語",
        r"日本語(?:力|能力)?\s*[:：]?\s*(?:ビジネス|流暢|ネイティブ|母国語|上級|中級|必須)",
        r"(?:ビジネス|流暢|ネイティブ|上級|中級)\s*(?:レベル)?(?:の)?日本語",
        r"日本語(?:力|能力)?(?:が|は)?必須",
        r"日本語での(?:業務|コミュニケーション|折衝|ディスカッション|開発)",
        r"jlpt\s*#?\s*[nn]?[123]\b",
        r"日本語能力試験\s*[123nn]+",
        r"n[123]\s*(?:レベル|相当|以上)",
    ]
    for pat in jp_phrases:
        m = re.search(pat, combined, re.IGNORECASE)
        if m:
            return False, f"Requires non-basic Japanese: {m.group(0)}"

    # 3. English phrases requiring business/fluent/advanced/native Japanese or Japanese proficiency
    en_patterns = [
        r"\bbusiness[- ]level\s+japanese\b",
        r"\bbusiness\s+japanese\b",
        r"\bfluent\s+(?:in\s+)?japanese\b",
        r"\bjapanese\s+(?:is\s+)?fluent\b",
        r"\bjapanese\s*[:：-]\s*(?:fluent|business|advanced|intermediate|native)\b",
        r"\bnative\s+japanese\b",
        r"\bjapanese\s+native\b",
        r"\bjapanese\s+(?:language\s+)?proficiency(?!\s*[:：-]?\s*(?:none|not\s+required|basic|beginner|entry))\b",
        r"\bproficien(?:t|cy)\s+in\s+japanese\b",
        r"\bjapanese\s+(?:is\s+)?mandatory\b",
        r"\b(?:must\s+speak|must\s+be\s+fluent\s+in)\s+japanese\b",
        r"\bjapanese\s+speaker\b",
        r"\bjapanese\s+speaking\b",
        r"\bjlpt\s*#?\s*[nn]?[123]\b",
        r"\bstrong\s+conversational\s+japanese\b",
        r"\bconversational\s+japanese\s*\(business\s+level\)",
        r"\bjapanese\s*\(.*?business.*?\)",
        r"\(business\s+level\)",
        r"(?<!no\s)(?<!not\s)\bjapanese\s+language\s+required\b",
    ]
    for pat in en_patterns:
        m = re.search(pat, c_lower)
        if m:
            return False, f"Requires non-basic Japanese: {m.group(0)}"

    return True, ""


def is_international_role(location: str) -> bool:
    """Check if location is strictly outside India and not Remote."""
    if not location:
        return False
    loc = location.lower()
    if "remote" in loc:
        return False
    india_markers = [
        "india", "noida", "gurugram", "gurgaon", "bangalore", "bengaluru",
        "delhi", "hyderabad", "pune", "mumbai", "chennai", "kolkata", "ahmedabad"
    ]
    if any(m in loc for m in india_markers):
        return False
    return True


def check_visa_sponsorship(title: str, description: str, tags: list[str], portal: str = "") -> str:
    """Detect visa sponsorship availability: 'sponsored', 'no_sponsorship', or 'unspecified'.

    Evaluates:
    1. Dedicated abroad tags from TokyoDev / Japan Dev.
    2. Explicit negative/restrictive phrases (citizens only, no sponsorship).
    3. Explicit positive phrases (visa sponsorship provided, relocation assistance).
    """
    tag_str = " ".join(tags).lower()
    corpus = f"{title} {description} {tag_str}".lower()

    # 1. Dedicated abroad tags from TokyoDev / Japan Dev / Relocate.me
    if portal in ("tokyodev-search", "japandev-search", "relocateme-search") or any(k in portal.lower() for k in ["tokyo", "japan"]):
        if any(w in tag_str for w in ["apply from abroad", "abroad", "visa sponsorship", "apply_from_abroad", "relocation support"]):
            return "sponsored"

    # 2. Restrictive phrases (no sponsorship / citizen/PR only)
    negative_patterns = [
        r"\b(?:no|not|cannot|unable\s+to|without)\s+(?:provide\s+)?visa\s+sponsorship\b",
        r"\b(?:visa\s+)?sponsorship\s+(?:is\s+)?not\s+(?:available|offered|provided|supported)\b",
        r"\b(?:must|require[ds]?)\s+(?:be\s+)?(?:legally\s+)?authorized\s+to\s+work\s+(?:without\s+sponsorship|in\s+[a-z\s]+)\b",
        r"\bno\s+sponsorship\b",
        r"\b(?:citizens|pr|permanent\s+residents)\s+only\b",
        r"\bvalid\s+(?:work\s+)?permit\s+required\b",
        r"\bnot\s+eligible\s+for\s+sponsorship\b",
        r"\bwe\s+do\s+not\s+sponsor\b",
        r"\bdoes\s+not\s+offer\s+sponsorship\b",
        r"\bmust\s+have\s+existing\s+right\s+to\s+work\b",
    ]
    for pat in negative_patterns:
        if re.search(pat, corpus):
            return "no_sponsorship"

    # 3. Positive sponsorship phrases
    positive_patterns = [
        r"\bvisa\s+sponsorship\s+(?:is\s+)?(?:available|offered|provided|supported)\b",
        r"\b(?:relocation|visa)\s+(?:support|assistance|allowance)\b",
        r"\b(?:will|can)\s+sponsor\s+(?:a\s+)?visa\b",
        r"\b(?:eligible|open)\s+for\s+(?:visa\s+)?sponsorship\b",
        r"\bapply\s+from\s+abroad\b",
        r"\boverseas\s+applicants?\s+welcome\b",
        r"\bwork\s+visa\s+sponsorship\b",
        r"\bwe\s+sponsor\b",
        r"\bsponsorship\s+available\b",
    ]
    for pat in positive_patterns:
        if re.search(pat, corpus):
            return "sponsored"

    return "unspecified"


def check_relocation_support(title: str, description: str, tags: list[str]) -> str:
    """Detect relocation support availability: 'provided', 'not_provided', or 'unspecified'.

    Evaluates:
    1. Dedicated tags (relocation, relocation support, relocation assistance).
    2. Explicit negative phrases (no relocation, relocation not provided).
    3. Explicit positive phrases (relocation assistance/support/allowance/package provided).
    """
    tag_str = " ".join(tags).lower()
    corpus = f"{title} {description} {tag_str}".lower()

    if any(k in tag_str for k in ["relocation", "relocation support", "relocation assistance", "relocation package"]):
        return "provided"

    if re.search(r"\b(?:no\s+relocation|relocation\s+(?:is\s+)?not\s+(?:provided|supported|covered|offered|available))\b", corpus):
        return "not_provided"

    positive_reloc_patterns = [
        r"\brelocation\s+(?:support|assistance|package|allowance|bonus|provided|benefits?)\b",
        r"\b(?:provide|offers?|including)\s+relocation\b",
        r"\brelocate\s+to\b",
        r"\brelocation\s+to\b",
        r"\bhelp\s+with\s+relocation\b",
    ]
    for pat in positive_reloc_patterns:
        if re.search(pat, corpus):
            return "provided"

    return "unspecified"


def assess_fit(
    title: str,
    company: str,
    description: str,
    tags: list[str],
    location: str = "",
    portal: str = "",
    relocation_status: str = "",
) -> str:
    corpus = f"{title} {company} {description} {' '.join(tags)}".lower()
    t_lower = title.lower()

    def _is_low_intl_lacking_relocation() -> bool:
        if not is_international_role(location):
            return False
        effective_reloc = relocation_status
        if not effective_reloc or effective_reloc == "unspecified":
            detected_reloc = check_relocation_support(title, description, tags)
            if detected_reloc != "unspecified":
                effective_reloc = detected_reloc
            elif company:
                effective_reloc = lookup_company_visa_policy(company, location).get("relocation_support", "unspecified")
        return effective_reloc != "provided"

    # Reject non-tech business roles
    unwanted_roles = [
        "sales", "account executive", "marketing", "recruiter", "talent acquisition",
        "finance", "accountant", "legal", "human resources", "hr", "operations manager",
        "customer support", "customer success", "business development", "product manager"
    ]
    if any(re.search(r"\b" + re.escape(w) + r"\b", t_lower) for w in unwanted_roles):
        if not any(k in t_lower for k in ["sdet", "test automation", "qa engineer", "software development engineer in test"]):
            return "reject"

    # Reject intern, trainee, student, and fresh campus graduate roles (Candidate has ~4 years experience since Jan 2023)
    intern_roles = [
        r"\bintern\b", r"\binternship\b", r"\btrainee\b", r"\bapprentice\b",
        r"\bapprenticeship\b", r"\bstudent\b", r"\bworking\s+student\b", r"\bco-?op\b",
        r"\bfellowship\b", r"\bgraduate\s+engineer\b", r"\bgraduate\s+software\b",
        r"\bgraduate\s+developer\b", r"\bgraduate\s+trainee\b", r"\bgraduate\s+programme\b",
        r"\bgraduate\s+program\b", r"\bcampus\b", r"\bfresh\s+graduate\b"
    ]
    if any(re.search(pat, t_lower) for pat in intern_roles):
        return "reject"

    # Reject unrelated tech domains (Security, DevOps, Cloud Infrastructure, Data Science, Hardware, UI Design, Full Stack/Frontend)
    # unless it explicitly has SDET/QA testing title (e.g. "SDET - Security Testing")
    has_explicit_qa_title = any(k in t_lower for k in [
        "sdet", "qa engineer", "quality engineer", "software development engineer in test",
        "software engineer in test", "test automation engineer", "qa automation", "automation tester",
        "qa developer", "test developer"
    ])

    unrelated_tech = [
        "security", "cybersecurity", "cyber security", "offensive security",
        "iam", "penetration", "pentest", "soc analyst",
        "devops", "site reliability", "sre", "cloud architect", "cloud engineer",
        "network engineer", "system administrator", "sysadmin", "database administrator",
        "data scientist", "machine learning", "ai researcher", "firmware", "embedded developer",
        "embedded software", "hardware engineer", "asic", "fpga", "ui/ux",
        "frontend developer", "frontend", "front-end", "full stack", "fullstack", "full-stack",
        "web developer", "ios developer", "android developer", "mobile developer"
    ]
    if any(re.search(r"\b" + re.escape(w) + r"\b", t_lower) for w in unrelated_tech):
        if not has_explicit_qa_title:
            return "reject"

    # Reject pure developer/programmer roles without QA / test / SDET in title
    if re.search(r"\b(developer|programmer)\b", t_lower) and not has_explicit_qa_title:
        return "reject"

    # Reject executive and high management roles (Candidate has ~4 years experience since Jan 2023)
    executive_roles = [
        "vice president", "avp", "vp", "director", "head of", "chief", "principal",
        "staff engineer", "engineering manager", "general manager"
    ]
    if any(re.search(r"\b" + re.escape(w) + r"\b", t_lower) for w in executive_roles):
        return "reject"

    # Exclude Reddit per user request
    if company.lower().strip() == "reddit":
        return "reject"

    # Reject roles requiring > 5 years experience or high-seniority leadership (experience capped at 5)
    is_exp_ok, _reason = check_experience_fit(title, description, tags)
    if not is_exp_ok:
        return "reject"

    # Deal-breaker: Japanese language requirement must be basic or none
    is_jp_ok, _jp_reason = check_japanese_language_fit(title, description, tags)
    if not is_jp_ok:
        return "reject"

    # Deal-breaker: International on-site role with explicit lack of visa sponsorship
    visa_status = check_visa_sponsorship(title, description, tags, portal)
    if is_international_role(location) and visa_status == "no_sponsorship":
        return "reject"

    # Note: Pure TS/JS/Playwright roles are NOT pre-rejected by regex here —
    # they pass through to Gemini so context (e.g. "Java/Selenium welcome") is evaluated properly.
    has_java = "java" in corpus and not ("javascript" in corpus and "java" not in corpus.replace("javascript", ""))
    is_pure_ts_js = (any(k in corpus for k in ["typescript", "javascript", "cypress"]) or "playwright" in corpus) and not has_java

    # Check for SDET / QA relevance
    is_sdet_or_qa = any(t in t_lower for t in ["sdet", "software development engineer in test", "software engineer in test", "automation", "qa", "quality", "test", "tester"])
    is_dev_with_test = ("software engineer" in t_lower or "developer" in t_lower) and any(k in corpus for k in ["automation", "testing", "selenium", "rest assured", "junit", "testng", "playwright"])

    if not (is_sdet_or_qa or is_dev_with_test):
        # Only retain as "low" if it is at least a backend software development role without deal-breakers
        is_general_dev = any(t in t_lower for t in ["backend engineer", "backend software engineer", "java engineer"])
        if is_general_dev:
            if _is_low_intl_lacking_relocation():
                return "reject"
            return "low"
        return "reject"

    has_core_skills = (
        (has_java and any(k in corpus for k in ["selenium", "appium", "automation", "api", "rest", "backend", "playwright"])) or
        any(k in corpus for k in ["payments", "payment gateway", "fintech", "banking", "emi", "card transactions", "upi"])
    )

    # Check if any programming language is mentioned in corpus
    prog_languages = [
        r"\bjava\b", r"\bpython\b", r"\btypescript\b", r"\bjavascript\b",
        r"\bc#\b", r"\bc\+\+\b", r"\bgolang\b", r"\bruby\b", r"\bphp\b",
        r"\bkotlin\b", r"\bswift\b", r"\brust\b", r"\bscala\b", r"\bdart\b"
    ]
    has_any_prog_lang = any(re.search(pat, corpus) for pat in prog_languages)

    if is_sdet_or_qa and has_core_skills:
        return "high"

    # Playwright/TS/JS QA roles without explicit Java pass through as medium so Gemini evaluates language flexibility
    if is_sdet_or_qa and is_pure_ts_js:
        return "medium"
    elif is_sdet_or_qa and not has_any_prog_lang:
        # If an opening does not mention any programming language, mark it high
        return "high"
    elif is_sdet_or_qa or is_dev_with_test or any(k in corpus for k in ["jmeter", "k6", "performance", "ci/cd", "jenkins"]):
        return "medium"

    if _is_low_intl_lacking_relocation():
        return "reject"
    return "low"


def fetch_single_job_detail(job: dict) -> dict:
    """Fetch full job posting details using the installed portal CLI's detail command."""
    url = (job.get("url") or "").strip()
    portal = job.get("_portal") or ""
    if not url:
        return job

    # If already has substantial description (e.g. from Greenhouse), skip re-fetching
    if len(job.get("description") or "") > 200:
        return job

    # Fast title-based deal-breaker check to avoid spending network/CLI resources
    title = job.get("title") or ""
    company = job.get("company") or ""
    loc = job.get("location") or ""
    if assess_fit(title, company, "", [], location=loc, portal=portal) == "reject":
        return job

    cli_map = {
        "linkedin-search": ".agents/skills/linkedin-search/cli/src/cli.ts",
        "tokyodev-search": ".agents/skills/tokyodev-search/cli/src/cli.ts",
        "freehire-search": ".agents/skills/freehire-search/cli/src/cli.ts",
        "japandev-search": ".agents/skills/japandev-search/cli/src/cli.ts",
        "japan-tech-search": ".agents/skills/japan-tech-search/cli/src/cli.ts",
        "greenhouse-search": ".agents/skills/greenhouse-search/cli/src/cli.ts",
        "teksystems-jp-search": ".agents/skills/teksystems-jp-search/cli/src/cli.ts",
        "relocateme-search": ".agents/skills/relocateme-search/cli/src/cli.ts",
        "ascendion-search": ".agents/skills/ascendion-search/cli/src/cli.ts",
        "michaelpage-jp-search": ".agents/skills/michaelpage-jp-search/cli/src/cli.ts",
        "ashby-search": ".agents/skills/ashby-search/cli/src/cli.ts",
        "amazon-search": ".agents/skills/amazon-search/cli/src/cli.ts",
    }
    cli_rel = cli_map.get(portal)
    if not cli_rel:
        return job

    cli_path = ROOT / cli_rel
    if not cli_path.exists():
        return job

    cmd = ["bun", "run", str(cli_path), "detail", url, "--format", "json"]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=20, cwd=str(ROOT))
        if proc.returncode == 0 and proc.stdout.strip():
            data = json.loads(proc.stdout)
            if isinstance(data, dict):
                desc = data.get("description")
                if desc:
                    job["description"] = desc
                if data.get("isActive") is False:
                    job["is_active"] = False
                if data.get("seniority") and not job.get("seniority"):
                    job["seniority"] = data.get("seniority")
                if data.get("employmentType") and not job.get("employmentType"):
                    job["employmentType"] = data.get("employmentType")
    except Exception:
        pass
    return job


def fetch_all_candidate_details(jobs: list[dict], max_workers: int = 6) -> list[dict]:
    """Fetch full job descriptions in parallel for all newly discovered candidate jobs."""
    if not jobs:
        return jobs
    print(f"Fetching full job descriptions and details for {len(jobs)} new candidate postings (parallel workers: {max_workers})...", flush=True)
    updated_jobs = [None] * len(jobs)
    completed = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
        future_to_idx = {executor.submit(fetch_single_job_detail, j): i for i, j in enumerate(jobs)}
        for future in concurrent.futures.as_completed(future_to_idx):
            idx = future_to_idx[future]
            completed += 1
            try:
                updated_jobs[idx] = future.result()
            except Exception:
                updated_jobs[idx] = jobs[idx]
            j_res = updated_jobs[idx] or jobs[idx]
            desc_len = len(j_res.get("description") or "")
            portal_name = j_res.get("_portal", "portal")
            company_name = (j_res.get("company") or "Unknown")[:22]
            title_name = (j_res.get("title") or "Unknown")[:28]
            print(f"  [{completed:02d}/{len(jobs):02d}] {portal_name:18} | {company_name:22} | {title_name} ({desc_len} chars)", flush=True)

    fetched_count = sum(1 for j in updated_jobs if j and len(j.get("description") or "") > 50)
    print(f"Successfully retrieved full descriptions for {fetched_count}/{len(jobs)} candidate postings.", flush=True)
    return [j for j in updated_jobs if j is not None]


def enrich_jobs_with_llm(jobs: list[dict]) -> tuple[list[dict], str]:
    """Enrich candidate jobs with Gemini LLM fit assessment, match rationale, and executive summary.

    Returns (enriched_jobs, executive_summary).
    Gracefully falls back to existing heuristic values if GEMINI_API_KEY is missing or on any failure.
    """
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key or not api_key.strip():
        print("GEMINI_API_KEY not configured. Using heuristic regex scoring.")
        return jobs, ""

    try:
        from google import genai
        from google.genai import types
    except ImportError:
        print("google-genai package not installed. Using heuristic regex scoring.")
        return jobs, ""

    if not jobs:
        return jobs, ""

    print(f"Calling Gemini LLM to assess fit and enrich {len(jobs)} jobs (evaluating full descriptions)...", flush=True)
    try:
        client = genai.Client(api_key=api_key.strip())
        primary_model = os.environ.get("GEMINI_MODEL", "gemini-3.8-flash")
        candidate_models = []
        for m in [primary_model, "gemini-3.8-flash", "gemini-3.5-flash-lite", "gemini-3.6-flash", "gemini-flash-lite-latest"]:
            if m and m not in candidate_models:
                candidate_models.append(m)

        max_retries = int(os.environ.get("GEMINI_MAX_RETRIES", "5"))

        now_dt = datetime.now()
        exp_months = (now_dt.year - 2023) * 12 + (now_dt.month - 1) + 1
        exp_years = round(exp_months / 12, 1)
        exp_str = f"~{exp_years:.1f} years (since Jan 2023)"

        system_instruction = (
            "You are a career advisor operating strictly in Caveman voice per candidate instructions. "
            "Caveman rules: Answer first. Terse. Fluff dies, facts survive. No greetings, hedging, or pleasantries. "
            "Fragments fine. Every word earns its place. "
            "Evaluate scraped job listings against candidate profile. "
            "Candidate core: SDET / QA Automation Engineer (Java, Selenium, Appium, Rest Assured, Playwright, JMeter, k6, SQL, MongoDB, FinTech/Payments, AI-assisted QA workflows). "
            "Assign fit: 'high', 'medium', 'low', or 'reject'. "
            "If an opening is an SDET / QA / AI Test role and does NOT mandate a single incompatible language (e.g. language-agnostic, mobile/API QA, or welcomes Java/Selenium engineers willing to use Playwright/TS/Python), mark fit 'high' or 'medium' (NOT 'reject'). "
            "ABSOLUTE PRECEDENCE ON DEAL-BREAKERS: Deal-breakers override everything else. "
            "If ANY deal-breaker is met, assign 'reject'. "
            "CRITICAL DEAL-BREAKERS (MUST MARK fit: reject): "
            "1. Japanese language: Must be Basic or None. Reject any role where: "
            "(a) Job title or description is predominantly in Japanese (kanji/kana), "
            "(b) Role requires JLPT N1-N3 or business/fluent/native/advanced/intermediate Japanese, "
            "(c) Japanese is required for daily communication. English-only or basic/none Japanese is accepted. "
            f"2. Experience cap: Candidate has {exp_str} full-time experience. Reject roles requiring >= 6 years (6+, 7+, 8+, 10+ yrs, or 6年以上). Roles asking 2-5 years (including '5+ years' if strong domain/AI-QA match) are welcomed. "
            "3. Strictly locked TS/JS-only: Reject ONLY if role strictly mandates production TypeScript/JavaScript/Cypress/Playwright AND shows zero openness to Java/Selenium/other OOP languages. If Java, Selenium, Python, or 'willing to move/learn' is accepted, mark 'high' or 'medium' instead of 'reject'! "
            "4. Unrelated domains & Seniority: Reject DevOps, SRE, Security, Data Science, Frontend/Fullstack dev without QA, and Executive/Staff/Principal/Manager roles. "
            "5. Low-fit international roles: If low fit, outside India (not Remote), and relocation is not_provided or unspecified, mark 'reject'. "
            "MATCH REASON RULE: Keep 'match_reason' \"\" for reject/low unless explaining a key rejection/caveat. For 'high'/'medium', give a terse 4-8 word Caveman highlight (e.g. 'Remote SDET, Playwright/API, Java welcome', 'FinTech payment stack match') or \"\" if generic. "
            "VISA & RELOCATION ASSESSMENT: "
            "For every international role (outside India), evaluate from description, company hiring policy, or sponsorship signals whether company sponsors visas ('sponsored', 'no_sponsorship', or 'unspecified') and provides relocation ('provided', 'not_provided', or 'unspecified')."
        )

        profile_content = load_candidate_profile(ROOT)

        start_time = time.time()
        max_enrich_seconds = int(os.environ.get("GEMINI_MAX_TIMEOUT_SECONDS", "900"))

        batch_size = 20
        max_llm_workers = max(1, int(os.environ.get("GEMINI_MAX_WORKERS", "3")))
        evals_by_id = {}
        exec_summaries = []
        llm_lock = threading.Lock()
        batch_ranges = list(enumerate(range(0, len(jobs), batch_size), 1))
        total_batches = len(batch_ranges)

        def _process_llm_batch(b_num: int, b_start: int) -> None:
            b_jobs = jobs[b_start : b_start + batch_size]
            current_primary = candidate_models[0]
            print(f"  [Batch {b_num}/{total_batches}] Sending {len(b_jobs)} jobs to Gemini ({current_primary})...", flush=True)
            batch_payload = []
            for b_idx, j in enumerate(b_jobs):
                global_idx = b_start + b_idx
                # Clean whitespace and cap at 4,000 chars to avoid bloated legal/EEO boilerplate
                desc = j.get("description") or j.get("snippet") or ""
                desc_clean = re.sub(r"\s+", " ", desc).strip()
                if len(desc_clean) > 4000:
                    desc_clean = desc_clean[:4000] + "... [truncated]"
                batch_payload.append({
                    "id": global_idx,
                    "title": j.get("title", ""),
                    "company": j.get("company", ""),
                    "location": j.get("location", ""),
                    "portal": j.get("_portal", ""),
                    "workMode": j.get("workMode") or j.get("work_mode") or "",
                    "description": desc_clean,
                })

            prompt = f"""
Candidate Profile:
{profile_content}

Scraped Job Listings:
{json.dumps(batch_payload, indent=2)}

Instructions:
1. For each job (matched by integer "id"):
   - Read FULL job description, responsibilities, technical requirements, and experience.
   - Assign "fit" based on candidate alignment:
     * "high" (Top Priority - Direct Core Match):
       - Primary SDET, QA Automation, AI Test Engineer, or Test Engineering roles using JAVA (Java + Selenium/Appium/Rest Assured/TestNG/JUnit) or FinTech/Payments testing.
       - Language-agnostic QA/SDET roles, or Playwright/automation roles that explicitly accept Java/Selenium engineers willing to transition.
       - Roles matching the candidate's target experience range in the Candidate Profile.
       - Locations: India, Remote, or verified visa-sponsored international openings.
     * "medium" (Similar Opening / Welcomed / Adjacent Match):
       - Adjacent testing: Functional QA, Manual Testing, QA Analyst, Test Analyst, Software Quality Engineer, AI QA Engineer.
       - Playwright/TypeScript/Python automation roles where experience in OOP automation (Java/Selenium) is transferable or not strictly excluded.
       - Backend Java roles with test automation responsibilities.
       - Performance testing (JMeter, k6), Database testing (SQL, MongoDB), or API testing.
       - Roles in target international hubs (Singapore, Malaysia, Dubai/UAE, Japan, Australia, New Zealand, APAC, UK/Europe) where visa sponsorship is unmentioned/unspecified.
     * "low" (Weak Fit / Low Relevance / Borderline Match - Kept in ranking, below high/medium):
       - Secondary testing tools or niche QA roles (e.g. embedded testing, hardware test, purely manual legacy QA without automation) without violating strict deal-breakers (India/Remote only, or international with confirmed relocation support).
       - Lower-priority technical openings that are NOT strict deal-breakers.
       - NOTE: If a role has low fit, is located outside India (and not Remote), and does NOT provide relocation (or is unspecified), strictly assign "reject" instead of "low"!
     * "reject" (Strict Deal-breakers - TRASH / DISCARD):
       - Low-fit international role without relocation: Strictly reject any role assessed as low fit that is outside India (and not Remote) where relocation assistance is not provided (or unspecified).
       - Pure non-testing developer roles: Reject any role that is purely feature development without testing/SDET focus (e.g. Full Stack Developer, Frontend Developer, Java Developer, Web Developer, Backend Developer, Mobile Developer).
       - Intern / Student / Graduate / Trainee roles: Reject any internship, apprentice, trainee, student worker, or fresh campus graduate role (e.g. Intern, Internship, Graduate Software Engineer, Trainee).
       - Strictly locked TS/JS-only automation: Reject ONLY if role strictly requires TypeScript/JavaScript/Cypress/Playwright AND does NOT accept Java, Selenium, Python, or switching from other OOP test stacks.
       - Unrelated tech domains: Security Engineers, Cybersecurity, IAM, Cloud Architect, DevOps, SRE, Data Scientist, ML Engineer, Firmware/Embedded, pure Frontend UI developer, Full Stack Developer, or general Software Developer without QA/Test in title.
       - Experience capped at 5 years / Seniority: Reject roles requiring > 5 years (e.g. 6+, 7+, 8+, 10+ years, 6年以上), or Executive/Seniority (AVP, VP, Director, Head of, Principal, Staff Engineer, Engineering Manager).
       - Japanese must be Basic or None: Reject any role requiring Japanese above basic/none (Business, Fluent, Native, Advanced, Intermediate, JLPT N1/N2/N3).
       - Other non-English languages: Reject roles requiring German, Danish, French, etc.
       - Role is explicitly closed or requires existing local citizenship/PR with no visa sponsorship.
   - "match_reason": MUST BE EMPTY STRING "" by default to save tokens!
     ONLY output a brief comment (max 8 words, Caveman voice) if role has a TRULY UNIQUE fact (e.g. "PayPay payment stack match", "Explicit Tokyo visa sponsor"). Otherwise output "".
   - "visa_sponsorship": "sponsored" | "no_sponsorship" | "unspecified"
     Evaluate from description text or company sponsorship reputation whether foreign visa sponsorship is supported.
   - "relocation_support": "provided" | "not_provided" | "unspecified"
     Evaluate whether employer relocation package/assistance is provided.
   - "visa_notes": Brief note (under 8 words) if there is specific visa guidance (e.g. "relocation package included", "citizens only"). Otherwise "".
2. "executive_summary": 1 short punchy sentence in Caveman voice (under 12 words) summarizing standout unique opportunities.

Respond ONLY with valid JSON in this exact structure:
{{
  "executive_summary": "string",
  "evaluations": [
    {{
      "id": 0,
      "fit": "high" | "medium" | "low" | "reject",
      "match_reason": "string",
      "visa_sponsorship": "sponsored" | "no_sponsorship" | "unspecified",
      "relocation_support": "provided" | "not_provided" | "unspecified",
      "visa_notes": "string"
    }}
  ]
}}
"""

            available_models = list(candidate_models)
            for attempt in range(max_retries):
                cur_model = available_models[attempt % len(available_models)]
                try:
                    response = client.models.generate_content(
                        model=cur_model,
                        contents=prompt,
                        config=types.GenerateContentConfig(
                            system_instruction=system_instruction,
                            response_mime_type="application/json",
                            temperature=0.2,
                            http_options=types.HttpOptions(timeout=90000),
                        ),
                    )
                    resp_text = response.text or ""
                    data = json.loads(resp_text)
                    batch_evals = data.get("evaluations", [])
                    summary = (data.get("executive_summary") or "").strip()
                    with llm_lock:
                        for item in batch_evals:
                            evals_by_id[item.get("id")] = item
                        if summary:
                            exec_summaries.append(summary)
                    print(f"  [Batch {b_num}/{total_batches}] Received evaluations for {len(batch_evals)} jobs via {cur_model}.", flush=True)
                    break
                except Exception as batch_err:
                    err_msg = str(batch_err)
                    if any(term in err_msg for term in ["404", "NOT_FOUND"]) and len(available_models) > 1:
                        available_models = [m for m in available_models if m != cur_model]

                    if attempt + 1 < max_retries:
                        next_model = available_models[(attempt + 1) % len(available_models)]
                        sleep_sec = min(3 * (attempt + 1), 15)
                        print(f"  [Batch {b_num}/{total_batches}] Model {cur_model} error ({batch_err}). Retry {attempt + 1}/{max_retries} with {next_model} in {sleep_sec}s...", flush=True)
                        time.sleep(sleep_sec)
                    else:
                        print(f"  [Batch {b_num}/{total_batches}] All {max_retries} attempts failed ({batch_err}). Retaining profile heuristics for these roles.", flush=True)

        with concurrent.futures.ThreadPoolExecutor(max_workers=max_llm_workers) as llm_exec:
            for w_start in range(0, total_batches, max_llm_workers):
                elapsed = time.time() - start_time
                if elapsed >= max_enrich_seconds:
                    print(
                        f"⚠️ Timer reached {int(elapsed // 60)}m (max {int(max_enrich_seconds // 60)}m limit). "
                        f"Canceling remaining Gemini calls; sharing results enriched so far ({len(evals_by_id)}/{len(jobs)} jobs evaluated).",
                        flush=True,
                    )
                    if exec_summaries:
                        exec_summaries.append(f"(Enriched {len(evals_by_id)}/{len(jobs)} jobs before {int(max_enrich_seconds // 60)}m timer cutoff).")
                    break
                wave = batch_ranges[w_start : w_start + max_llm_workers]
                futs = [llm_exec.submit(_process_llm_batch, b_num, b_start) for b_num, b_start in wave]
                for fut in concurrent.futures.as_completed(futs):
                    fut.result()


        for idx, j in enumerate(jobs):
            ev = evals_by_id.get(idx)
            if ev:
                llm_fit = (ev.get("fit") or "").lower().strip()
                if llm_fit in ("high", "medium", "low", "reject"):
                    # Hard heuristic rejection is never revived
                    if j.get("fit") == "reject":
                        pass
                    else:
                        j["fit"] = llm_fit
                # Only keep match_reason if something unique was reported; otherwise keep empty to save space
                j["match_reason"] = (ev.get("match_reason") or "").strip()

                # Adopt LLM-detected visa sponsorship and relocation support if reported
                llm_visa = (ev.get("visa_sponsorship") or "").lower().strip()
                if llm_visa in ("sponsored", "no_sponsorship"):
                    j["visa_status"] = llm_visa
                llm_reloc = (ev.get("relocation_support") or "").lower().strip()
                if llm_reloc in ("provided", "not_provided"):
                    j["relocation_status"] = llm_reloc
                llm_notes = (ev.get("visa_notes") or "").strip()
                if llm_notes and not j.get("visa_notes"):
                    j["visa_notes"] = llm_notes
            else:
                j["match_reason"] = j.get("match_reason") or ""

            # Post-LLM safety guard: strict deal-breakers CANNOT be overridden by LLM
            title_chk = j.get("title") or ""
            company_chk = j.get("company") or ""
            desc_chk = j.get("description") or ""
            tags_chk = j.get("tags") or []
            loc_chk = j.get("location") or ""
            portal_chk = j.get("_portal") or ""
            reloc_chk = j.get("relocation_status") or "unspecified"
            post_fit = assess_fit(title_chk, company_chk, desc_chk, tags_chk, location=loc_chk, portal=portal_chk, relocation_status=reloc_chk)
            if post_fit == "reject":
                j["fit"] = "reject"
                if not j.get("match_reason") and is_international_role(loc_chk) and reloc_chk != "provided":
                    j["match_reason"] = "International low-fit role without provided relocation support."

            # If LLM assessed fit == "low" for an international role without provided relocation, reject it
            if j.get("fit") == "low" and is_international_role(loc_chk) and reloc_chk != "provided":
                j["fit"] = "reject"
                if not j.get("match_reason"):
                    j["match_reason"] = "International low-fit role without provided relocation support."

        combined_summary = " ".join(exec_summaries) if exec_summaries else ""
        print(f"Successfully enriched {len(evals_by_id)} jobs with Gemini.", flush=True)
        return jobs, combined_summary

    except Exception as e:
        print(f"Warning: Gemini enrichment failed ({e}). Retaining heuristic profile scoring.", flush=True)
        for j in jobs:
            j["match_reason"] = j.get("match_reason") or ""
        return jobs, ""



def generate_referral_links(company: str, title: str) -> tuple[str, str]:
    comp_clean = company.strip()
    recruiter_kw = f"{comp_clean} recruiter"
    role_kw = f"{comp_clean} SDET"
    for word in ["senior", "lead", "staff", "sdet", "qa", "automation"]:
        if word in title.lower():
            role_kw = f"{comp_clean} {word.upper()}"
            break

    recruiter_url = (
        f"https://www.linkedin.com/search/results/people/?keywords="
        f"{urllib.parse.quote_plus(recruiter_kw)}&origin=GLOBAL_SEARCH_HEADER"
    )
    peer_url = (
        f"https://www.linkedin.com/search/results/people/?keywords="
        f"{urllib.parse.quote_plus(role_kw)}&origin=GLOBAL_SEARCH_HEADER"
    )
    return recruiter_url, peer_url


def format_display_date(date_val: str | None) -> str:
    """Format YYYY-MM-DD or ISO timestamp into DD-MM-YYYY."""
    if not date_val:
        return ""
    val = date_val.strip()
    if "T" in val:
        val = val.split("T")[0]
    parts = val.split("-")
    if len(parts) == 3 and len(parts[0]) == 4:
        return f"{parts[2]}-{parts[1]}-{parts[0]}"
    return val


def run_all_searches(jobage_days: int = 1, on_hits=None) -> list[dict]:
    li_flag = f" --jobage {jobage_days}" if jobage_days > 0 else ""
    freehire_flag = f" --jobage {jobage_days}" if jobage_days > 0 else ""
    ashby_flag = f" --jobage {jobage_days}" if jobage_days > 0 else ""
    amazon_flag = f" --jobage {jobage_days}" if jobage_days > 0 else ""
    japan_tech_flag = f" --jobage {jobage_days}" if jobage_days > 0 else " --jobage 0"
    relocateme_flag = f" --jobage {jobage_days}" if jobage_days > 0 else " --jobage 0"
    michaelpage_flag = f" --jobage {jobage_days}" if jobage_days > 0 else ""

    queries = [
        # =====================================================================
        # 1. LinkedIn Job Network (India, Remote & APAC / International)
        # =====================================================================
        (f'bun run .agents/skills/linkedin-search/cli/src/cli.ts search -q "SDET" -l "India"{li_flag} --limit 30 --format json', "linkedin-search"),
        (f'bun run .agents/skills/linkedin-search/cli/src/cli.ts search -q "Software Development Engineer in Test" -l "India"{li_flag} --limit 25 --format json', "linkedin-search"),
        (f'bun run .agents/skills/linkedin-search/cli/src/cli.ts search -q "QA Automation Engineer" -l "India"{li_flag} --limit 25 --format json', "linkedin-search"),
        (f'bun run .agents/skills/linkedin-search/cli/src/cli.ts search -q "Software Engineer in Test" -l "India"{li_flag} --limit 25 --format json', "linkedin-search"),
        (f'bun run .agents/skills/linkedin-search/cli/src/cli.ts search -q "Automation QA Engineer" -l "India"{li_flag} --limit 20 --format json', "linkedin-search"),
        (f'bun run .agents/skills/linkedin-search/cli/src/cli.ts search -q "Test Automation Engineer" -l "India"{li_flag} --limit 20 --format json', "linkedin-search"),
        (f'bun run .agents/skills/linkedin-search/cli/src/cli.ts search -q "Quality Engineer" -l "India"{li_flag} --limit 20 --format json', "linkedin-search"),
        (f'bun run .agents/skills/linkedin-search/cli/src/cli.ts search -q "QA Engineer" -l "India"{li_flag} --limit 30 --format json', "linkedin-search"),
        (f'bun run .agents/skills/linkedin-search/cli/src/cli.ts search -q "AI Test Engineer" -l "India"{li_flag} --limit 20 --format json', "linkedin-search"),
        (f'bun run .agents/skills/linkedin-search/cli/src/cli.ts search -q "AI QA Engineer" -l "India"{li_flag} --limit 20 --format json', "linkedin-search"),
        (f'bun run .agents/skills/linkedin-search/cli/src/cli.ts search -q "Mobile QA Engineer" -l "India"{li_flag} --limit 15 --format json', "linkedin-search"),
        # Remote-filtered India & Global Remote
        (f'bun run .agents/skills/linkedin-search/cli/src/cli.ts search -q "SDET" -l "India" --remote remote{li_flag} --limit 25 --format json', "linkedin-search"),
        (f'bun run .agents/skills/linkedin-search/cli/src/cli.ts search -q "Software Engineer in Test" -l "India" --remote remote{li_flag} --limit 25 --format json', "linkedin-search"),
        (f'bun run .agents/skills/linkedin-search/cli/src/cli.ts search -q "QA Automation Engineer" -l "India" --remote remote{li_flag} --limit 25 --format json', "linkedin-search"),
        (f'bun run .agents/skills/linkedin-search/cli/src/cli.ts search -q "QA Engineer" -l "India" --remote remote{li_flag} --limit 25 --format json', "linkedin-search"),
        (f'bun run .agents/skills/linkedin-search/cli/src/cli.ts search -q "SDET" -l "Remote"{li_flag} --limit 25 --format json', "linkedin-search"),
        (f'bun run .agents/skills/linkedin-search/cli/src/cli.ts search -q "QA Automation Engineer" -l "Remote"{li_flag} --limit 25 --format json', "linkedin-search"),
        (f'bun run .agents/skills/linkedin-search/cli/src/cli.ts search -q "QA Engineer" -l "Remote"{li_flag} --limit 25 --format json', "linkedin-search"),
        (f'bun run .agents/skills/linkedin-search/cli/src/cli.ts search -q "AI Test Engineer" -l "Remote"{li_flag} --limit 20 --format json', "linkedin-search"),
        (f'bun run .agents/skills/linkedin-search/cli/src/cli.ts search -q "Software Engineer in Test" -l "Remote"{li_flag} --limit 25 --format json', "linkedin-search"),
        # APAC Tech & FinTech Hubs
        (f'bun run .agents/skills/linkedin-search/cli/src/cli.ts search -q "SDET" -l "Singapore"{li_flag} --limit 15 --format json', "linkedin-search"),
        (f'bun run .agents/skills/linkedin-search/cli/src/cli.ts search -q "QA Automation Engineer" -l "Singapore"{li_flag} --limit 15 --format json', "linkedin-search"),
        (f'bun run .agents/skills/linkedin-search/cli/src/cli.ts search -q "AI Test Engineer" -l "Singapore"{li_flag} --limit 15 --format json', "linkedin-search"),
        (f'bun run .agents/skills/linkedin-search/cli/src/cli.ts search -q "QA Engineer" -l "Singapore"{li_flag} --limit 15 --format json', "linkedin-search"),
        (f'bun run .agents/skills/linkedin-search/cli/src/cli.ts search -q "Software Engineer in Test" -l "Singapore"{li_flag} --limit 15 --format json', "linkedin-search"),
        (f'bun run .agents/skills/linkedin-search/cli/src/cli.ts search -q "SDET" -l "Malaysia"{li_flag} --limit 15 --format json', "linkedin-search"),
        (f'bun run .agents/skills/linkedin-search/cli/src/cli.ts search -q "QA Automation Engineer" -l "Malaysia"{li_flag} --limit 15 --format json', "linkedin-search"),
        (f'bun run .agents/skills/linkedin-search/cli/src/cli.ts search -q "QA Engineer" -l "Malaysia"{li_flag} --limit 15 --format json', "linkedin-search"),
        (f'bun run .agents/skills/linkedin-search/cli/src/cli.ts search -q "SDET" -l "Australia"{li_flag} --limit 15 --format json', "linkedin-search"),
        (f'bun run .agents/skills/linkedin-search/cli/src/cli.ts search -q "QA Automation Engineer" -l "Australia"{li_flag} --limit 15 --format json', "linkedin-search"),
        (f'bun run .agents/skills/linkedin-search/cli/src/cli.ts search -q "SDET" -l "Japan"{li_flag} --limit 15 --format json', "linkedin-search"),
        (f'bun run .agents/skills/linkedin-search/cli/src/cli.ts search -q "QA Automation Engineer" -l "Japan"{li_flag} --limit 15 --format json', "linkedin-search"),
        (f'bun run .agents/skills/linkedin-search/cli/src/cli.ts search -q "SDET" -l "Dubai, United Arab Emirates"{li_flag} --limit 15 --format json', "linkedin-search"),
        (f'bun run .agents/skills/linkedin-search/cli/src/cli.ts search -q "QA Automation Engineer" -l "Dubai, United Arab Emirates"{li_flag} --limit 15 --format json', "linkedin-search"),
        (f'bun run .agents/skills/linkedin-search/cli/src/cli.ts search -q "QA Engineer" -l "Dubai, United Arab Emirates"{li_flag} --limit 15 --format json', "linkedin-search"),
        # Europe / Tech Hubs
        (f'bun run .agents/skills/linkedin-search/cli/src/cli.ts search -q "SDET" -l "Europe"{li_flag} --limit 25 --format json', "linkedin-search"),
        (f'bun run .agents/skills/linkedin-search/cli/src/cli.ts search -q "QA Automation Engineer" -l "Europe"{li_flag} --limit 25 --format json', "linkedin-search"),
        (f'bun run .agents/skills/linkedin-search/cli/src/cli.ts search -q "AI Test Engineer" -l "Europe"{li_flag} --limit 15 --format json', "linkedin-search"),
        (f'bun run .agents/skills/linkedin-search/cli/src/cli.ts search -q "QA Engineer" -l "Europe"{li_flag} --limit 25 --format json', "linkedin-search"),
        (f'bun run .agents/skills/linkedin-search/cli/src/cli.ts search -q "Software Engineer in Test" -l "Europe"{li_flag} --limit 20 --format json', "linkedin-search"),
        (f'bun run .agents/skills/linkedin-search/cli/src/cli.ts search -q "SDET" -l "Germany"{li_flag} --limit 15 --format json', "linkedin-search"),
        (f'bun run .agents/skills/linkedin-search/cli/src/cli.ts search -q "QA Automation Engineer" -l "Germany"{li_flag} --limit 15 --format json', "linkedin-search"),
        (f'bun run .agents/skills/linkedin-search/cli/src/cli.ts search -q "SDET" -l "United Kingdom"{li_flag} --limit 15 --format json', "linkedin-search"),
        (f'bun run .agents/skills/linkedin-search/cli/src/cli.ts search -q "QA Automation Engineer" -l "United Kingdom"{li_flag} --limit 15 --format json', "linkedin-search"),

        # =====================================================================
        # 2. Greenhouse Job Boards (Premier Tech, FinTech & European Hubs)
        # =====================================================================
        ('bun run .agents/skills/greenhouse-search/cli/src/cli.ts search -q "sdet" --limit 25 --format json', "greenhouse-search"),
        ('bun run .agents/skills/greenhouse-search/cli/src/cli.ts search -q "software development engineer in test" --limit 20 --format json', "greenhouse-search"),
        ('bun run .agents/skills/greenhouse-search/cli/src/cli.ts search -q "qa engineer" --limit 25 --format json', "greenhouse-search"),
        ('bun run .agents/skills/greenhouse-search/cli/src/cli.ts search -q "qa automation engineer" --limit 20 --format json', "greenhouse-search"),
        ('bun run .agents/skills/greenhouse-search/cli/src/cli.ts search -q "software engineer in test" --limit 20 --format json', "greenhouse-search"),
        ('bun run .agents/skills/greenhouse-search/cli/src/cli.ts search -q "automation qa engineer" --limit 20 --format json', "greenhouse-search"),
        ('bun run .agents/skills/greenhouse-search/cli/src/cli.ts search -q "test automation engineer" --limit 20 --format json', "greenhouse-search"),
        ('bun run .agents/skills/greenhouse-search/cli/src/cli.ts search -q "quality engineer" --limit 20 --format json', "greenhouse-search"),
        ('bun run .agents/skills/greenhouse-search/cli/src/cli.ts search -q "ai test engineer" --limit 15 --format json', "greenhouse-search"),
        ('bun run .agents/skills/greenhouse-search/cli/src/cli.ts search -q "ai qa" --limit 15 --format json', "greenhouse-search"),
        ('bun run .agents/skills/greenhouse-search/cli/src/cli.ts search -q "mobile qa engineer" --limit 15 --format json', "greenhouse-search"),
        ('bun run .agents/skills/greenhouse-search/cli/src/cli.ts search --board stripe,airbnb,pinterest,datadog,cloudflare,adyen,revolut,coinbase,affirm,plaid,brex,figma,mongodb,remote,scaleai,payoneer -q "sdet" --limit 20 --format json', "greenhouse-search"),
        ('bun run .agents/skills/greenhouse-search/cli/src/cli.ts search --board stripe,airbnb,pinterest,datadog,cloudflare,adyen,revolut,coinbase,affirm,plaid,brex,figma,mongodb,remote,scaleai,payoneer -q "qa engineer" --limit 20 --format json', "greenhouse-search"),
        ('bun run .agents/skills/greenhouse-search/cli/src/cli.ts search --board stripe,airbnb,pinterest,datadog,cloudflare,adyen,revolut,coinbase,affirm,plaid,brex,figma,mongodb,remote,scaleai,payoneer -q "qa lead" --limit 15 --format json', "greenhouse-search"),
        ('bun run .agents/skills/greenhouse-search/cli/src/cli.ts search --board fxpro,cognite,agilerobotsse,arxroboticsgmbh,navvis,prolific,decathlontechnology,saasgroup -q "qa engineer" --limit 20 --format json', "greenhouse-search"),
        ('bun run .agents/skills/greenhouse-search/cli/src/cli.ts search --board fxpro,cognite,agilerobotsse,arxroboticsgmbh,navvis,prolific,decathlontechnology,saasgroup -q "sdet" --limit 20 --format json', "greenhouse-search"),
        ('bun run .agents/skills/greenhouse-search/cli/src/cli.ts search --board fxpro,cognite,agilerobotsse,arxroboticsgmbh,navvis,prolific,decathlontechnology,saasgroup -q "qa automation engineer" --limit 20 --format json', "greenhouse-search"),
        ('bun run .agents/skills/greenhouse-search/cli/src/cli.ts search --board traderepublicbank,monzo,wolt,sumup,n26,getyourguide,hellofresh,contentful,mirakl,algolia,doctolib,truecaller,moonfare -q "qa engineer" --limit 20 --format json', "greenhouse-search"),
        ('bun run .agents/skills/greenhouse-search/cli/src/cli.ts search --board traderepublicbank,monzo,wolt,sumup,n26,getyourguide,hellofresh,contentful,mirakl,algolia,doctolib,truecaller,moonfare -q "sdet" --limit 20 --format json', "greenhouse-search"),
        ('bun run .agents/skills/greenhouse-search/cli/src/cli.ts search --board traderepublicbank,monzo,wolt,sumup,n26,getyourguide,hellofresh,contentful,mirakl,algolia,doctolib,truecaller,moonfare -q "qa automation engineer" --limit 20 --format json', "greenhouse-search"),
        ('bun run .agents/skills/greenhouse-search/cli/src/cli.ts search -q "sdet" -l "europe" --limit 20 --format json', "greenhouse-search"),
        ('bun run .agents/skills/greenhouse-search/cli/src/cli.ts search -q "qa automation" -l "europe" --limit 20 --format json', "greenhouse-search"),

        # =====================================================================
        # 3. Ashby Job Boards (High-Growth Startups & Scale-Ups)
        # =====================================================================
        (f'bun run .agents/skills/ashby-search/cli/src/cli.ts search -q "QA"{ashby_flag} --limit 25 --format json', "ashby-search"),
        (f'bun run .agents/skills/ashby-search/cli/src/cli.ts search -q "SDET"{ashby_flag} --limit 20 --format json', "ashby-search"),
        (f'bun run .agents/skills/ashby-search/cli/src/cli.ts search -q "QA Automation Engineer"{ashby_flag} --limit 20 --format json', "ashby-search"),
        (f'bun run .agents/skills/ashby-search/cli/src/cli.ts search -q "AI Test Engineer"{ashby_flag} --limit 15 --format json', "ashby-search"),
        (f'bun run .agents/skills/ashby-search/cli/src/cli.ts search -q "AI QA"{ashby_flag} --limit 15 --format json', "ashby-search"),
        (f'bun run .agents/skills/ashby-search/cli/src/cli.ts search -q "Automation"{ashby_flag} --limit 20 --format json', "ashby-search"),
        (f'bun run .agents/skills/ashby-search/cli/src/cli.ts search -q "Quality"{ashby_flag} --limit 20 --format json', "ashby-search"),
        (f'bun run .agents/skills/ashby-search/cli/src/cli.ts search -q "QA" -l "Europe"{ashby_flag} --limit 20 --format json', "ashby-search"),
        (f'bun run .agents/skills/ashby-search/cli/src/cli.ts search -q "SDET" -l "Europe"{ashby_flag} --limit 20 --format json', "ashby-search"),
        (f'bun run .agents/skills/ashby-search/cli/src/cli.ts search -q "Automation" -l "Europe"{ashby_flag} --limit 20 --format json', "ashby-search"),

        # =====================================================================
        # 4. Amazon Jobs (Official amazon.jobs - AWS, Prime Video, Devices, Payments)
        # =====================================================================
        (f'bun run .agents/skills/amazon-search/cli/src/cli.ts search -q "SDET" -l "India"{amazon_flag} --limit 20 --format json', "amazon-search"),
        (f'bun run .agents/skills/amazon-search/cli/src/cli.ts search -q "Quality Assurance Engineer" -l "India"{amazon_flag} --limit 20 --format json', "amazon-search"),
        (f'bun run .agents/skills/amazon-search/cli/src/cli.ts search -q "AI Test Engineer" -l "India"{amazon_flag} --limit 15 --format json', "amazon-search"),
        (f'bun run .agents/skills/amazon-search/cli/src/cli.ts search -q "Software Development Engineer in Test" -l "India"{amazon_flag} --limit 15 --format json', "amazon-search"),
        (f'bun run .agents/skills/amazon-search/cli/src/cli.ts search -q "QA" -l "India"{amazon_flag} --limit 15 --format json', "amazon-search"),
        (f'bun run .agents/skills/amazon-search/cli/src/cli.ts search -q "SDET" -l "Remote"{amazon_flag} --limit 15 --format json', "amazon-search"),
        (f'bun run .agents/skills/amazon-search/cli/src/cli.ts search -q "Quality Assurance Engineer" -l "Remote"{amazon_flag} --limit 15 --format json', "amazon-search"),
        (f'bun run .agents/skills/amazon-search/cli/src/cli.ts search -q "SDET" -l "Europe"{amazon_flag} --limit 15 --format json', "amazon-search"),
        (f'bun run .agents/skills/amazon-search/cli/src/cli.ts search -q "Quality Assurance Engineer" -l "Europe"{amazon_flag} --limit 15 --format json', "amazon-search"),
        (f'bun run .agents/skills/amazon-search/cli/src/cli.ts search -q "Quality Assurance Engineer" -l "Japan"{amazon_flag} --limit 15 --format json', "amazon-search"),

        # =====================================================================
        # 4. Freehire ATS Aggregator
        # =====================================================================
        (f'bun run .agents/skills/freehire-search/cli/src/cli.ts search -q "SDET" --category qa{freehire_flag} --limit 20 --format json', "freehire-search"),
        (f'bun run .agents/skills/freehire-search/cli/src/cli.ts search -q "Software Development Engineer in Test" --category qa{freehire_flag} --limit 15 --format json', "freehire-search"),
        (f'bun run .agents/skills/freehire-search/cli/src/cli.ts search -q "QA Automation Engineer" --category qa{freehire_flag} --limit 15 --format json', "freehire-search"),
        (f'bun run .agents/skills/freehire-search/cli/src/cli.ts search -q "AI Test Engineer" --category qa{freehire_flag} --limit 15 --format json', "freehire-search"),
        (f'bun run .agents/skills/freehire-search/cli/src/cli.ts search -q "AI QA Engineer" --category qa{freehire_flag} --limit 15 --format json', "freehire-search"),
        (f'bun run .agents/skills/freehire-search/cli/src/cli.ts search -q "Software Engineer in Test" --category qa{freehire_flag} --limit 15 --format json', "freehire-search"),
        (f'bun run .agents/skills/freehire-search/cli/src/cli.ts search -q "Automation QA Engineer" --category qa{freehire_flag} --limit 15 --format json', "freehire-search"),
        (f'bun run .agents/skills/freehire-search/cli/src/cli.ts search -q "Test Automation Engineer" --category qa{freehire_flag} --limit 15 --format json', "freehire-search"),
        (f'bun run .agents/skills/freehire-search/cli/src/cli.ts search -q "QA Engineer" --category qa{freehire_flag} --limit 20 --format json', "freehire-search"),
        (f'bun run .agents/skills/freehire-search/cli/src/cli.ts search -q "Senior QA Engineer" --category qa{freehire_flag} --limit 20 --format json', "freehire-search"),
        (f'bun run .agents/skills/freehire-search/cli/src/cli.ts search -q "Quality Assurance Engineer" --category qa{freehire_flag} --limit 15 --format json', "freehire-search"),
        (f'bun run .agents/skills/freehire-search/cli/src/cli.ts search -q "Automation Tester" --category qa{freehire_flag} --limit 15 --format json', "freehire-search"),
        (f'bun run .agents/skills/freehire-search/cli/src/cli.ts search -q "Mobile QA Engineer" --category qa{freehire_flag} --limit 15 --format json', "freehire-search"),
        (f'bun run .agents/skills/freehire-search/cli/src/cli.ts search -q "QA Lead" --category qa{freehire_flag} --limit 15 --format json', "freehire-search"),
        (f'bun run .agents/skills/freehire-search/cli/src/cli.ts search -q "Software QA" --category qa{freehire_flag} --limit 15 --format json', "freehire-search"),
        (f'bun run .agents/skills/freehire-search/cli/src/cli.ts search --category qa --region eu,uk{freehire_flag} --limit 25 --format json', "freehire-search"),
        (f'bun run .agents/skills/freehire-search/cli/src/cli.ts search --category qa --region apac{freehire_flag} --limit 20 --format json', "freehire-search"),

        # =====================================================================
        # 4. TokyoDev (Japan Tech + Abroad Sponsorship)
        # =====================================================================
        ('bun run .agents/skills/tokyodev-search/cli/src/cli.ts search -q "sdet" --format json', "tokyodev-search"),
        ('bun run .agents/skills/tokyodev-search/cli/src/cli.ts search -q "software development engineer in test" --format json', "tokyodev-search"),
        ('bun run .agents/skills/tokyodev-search/cli/src/cli.ts search -q "qa engineer" --format json', "tokyodev-search"),
        ('bun run .agents/skills/tokyodev-search/cli/src/cli.ts search -q "qa automation engineer" --format json', "tokyodev-search"),
        ('bun run .agents/skills/tokyodev-search/cli/src/cli.ts search -q "software engineer in test" --format json', "tokyodev-search"),
        ('bun run .agents/skills/tokyodev-search/cli/src/cli.ts search -q "test automation engineer" --format json', "tokyodev-search"),
        ('bun run .agents/skills/tokyodev-search/cli/src/cli.ts search -q "ai test" --format json', "tokyodev-search"),
        ('bun run .agents/skills/tokyodev-search/cli/src/cli.ts search -c "quality-assurance" -l "apply_from_abroad" --format json', "tokyodev-search"),
        ('bun run .agents/skills/tokyodev-search/cli/src/cli.ts search -q "Autify" --format json', "tokyodev-search"),
        ('bun run .agents/skills/tokyodev-search/cli/src/cli.ts search -q "Money Forward" --format json', "tokyodev-search"),

        # =====================================================================
        # 5. Japan Dev (Curated Tech Opportunities)
        # =====================================================================
        ('bun run .agents/skills/japandev-search/cli/src/cli.ts search -q "sdet" --format json', "japandev-search"),
        ('bun run .agents/skills/japandev-search/cli/src/cli.ts search -q "qa engineer" --format json', "japandev-search"),
        ('bun run .agents/skills/japandev-search/cli/src/cli.ts search -q "software engineer in test" --format json', "japandev-search"),
        ('bun run .agents/skills/japandev-search/cli/src/cli.ts search -q "test automation" --format json', "japandev-search"),
        ('bun run .agents/skills/japandev-search/cli/src/cli.ts search -q "ai test" --format json', "japandev-search"),
        ('bun run .agents/skills/japandev-search/cli/src/cli.ts search -q "qa" --format json', "japandev-search"),
        ('bun run .agents/skills/japandev-search/cli/src/cli.ts search -l "apply_from_abroad" --format json', "japandev-search"),
        ('bun run .agents/skills/japandev-search/cli/src/cli.ts search -q "Autify" --format json', "japandev-search"),
        ('bun run .agents/skills/japandev-search/cli/src/cli.ts search -q "Money Forward" --format json', "japandev-search"),

        # =====================================================================
        # 6. Japan Tech Direct Portals (PayPay, Mercari, SmartNews, CADDi, Rakuten)
        # =====================================================================
        (f'bun run .agents/skills/japan-tech-search/cli/src/cli.ts search -q "sdet"{japan_tech_flag} --limit 20 --format json', "japan-tech-search"),
        (f'bun run .agents/skills/japan-tech-search/cli/src/cli.ts search -q "qa"{japan_tech_flag} --limit 25 --format json', "japan-tech-search"),
        (f'bun run .agents/skills/japan-tech-search/cli/src/cli.ts search -q "automation"{japan_tech_flag} --limit 20 --format json', "japan-tech-search"),
        (f'bun run .agents/skills/japan-tech-search/cli/src/cli.ts search -q "ai test"{japan_tech_flag} --limit 15 --format json', "japan-tech-search"),
        (f'bun run .agents/skills/japan-tech-search/cli/src/cli.ts search -q "test engineer"{japan_tech_flag} --limit 20 --format json', "japan-tech-search"),

        # =====================================================================
        # 7. Michael Page Japan (Specialist Tech, QA & SDET Recruitment)
        # =====================================================================
        (f'bun run .agents/skills/michaelpage-jp-search/cli/src/cli.ts search -q "sdet"{michaelpage_flag} --limit 15 --format json', "michaelpage-jp-search"),
        (f'bun run .agents/skills/michaelpage-jp-search/cli/src/cli.ts search -q "qa"{michaelpage_flag} --limit 20 --format json', "michaelpage-jp-search"),
        (f'bun run .agents/skills/michaelpage-jp-search/cli/src/cli.ts search -q "automation"{michaelpage_flag} --limit 15 --format json', "michaelpage-jp-search"),
        (f'bun run .agents/skills/michaelpage-jp-search/cli/src/cli.ts search -q "ai test"{michaelpage_flag} --limit 15 --format json', "michaelpage-jp-search"),
        (f'bun run .agents/skills/michaelpage-jp-search/cli/src/cli.ts search -q "test engineer"{michaelpage_flag} --limit 15 --format json', "michaelpage-jp-search"),

        # =====================================================================
        # 8. Relocate.me (Curated International Relocation & Visa Sponsorship)
        # =====================================================================
        (f'bun run .agents/skills/relocateme-search/cli/src/cli.ts search -q "sdet"{relocateme_flag} --limit 15 --format json', "relocateme-search"),
        (f'bun run .agents/skills/relocateme-search/cli/src/cli.ts search -q "qa"{relocateme_flag} --limit 15 --format json', "relocateme-search"),
        (f'bun run .agents/skills/relocateme-search/cli/src/cli.ts search -q "automation"{relocateme_flag} --limit 15 --format json', "relocateme-search"),
        (f'bun run .agents/skills/relocateme-search/cli/src/cli.ts search -q "ai test"{relocateme_flag} --limit 15 --format json', "relocateme-search"),
        (f'bun run .agents/skills/relocateme-search/cli/src/cli.ts search -q "test engineer"{relocateme_flag} --limit 15 --format json', "relocateme-search"),

        # =====================================================================
        # 9. TEKsystems Japan (Specialist Tech & QA Staffing)
        # =====================================================================
        ('bun run .agents/skills/teksystems-jp-search/cli/src/cli.ts search -q "sdet" --limit 15 --format json', "teksystems-jp-search"),
        ('bun run .agents/skills/teksystems-jp-search/cli/src/cli.ts search -q "qa" --limit 20 --format json', "teksystems-jp-search"),
        ('bun run .agents/skills/teksystems-jp-search/cli/src/cli.ts search -q "automation" --limit 15 --format json', "teksystems-jp-search"),
        ('bun run .agents/skills/teksystems-jp-search/cli/src/cli.ts search -q "ai test" --limit 15 --format json', "teksystems-jp-search"),

        # =====================================================================
        # 10. Ascendion Careers (India, Remote & Global Tech Roles)
        # =====================================================================
        ('bun run .agents/skills/ascendion-search/cli/src/cli.ts search -q "sdet" --limit 15 --format json', "ascendion-search"),
        ('bun run .agents/skills/ascendion-search/cli/src/cli.ts search -q "qa" --limit 20 --format json', "ascendion-search"),
        ('bun run .agents/skills/ascendion-search/cli/src/cli.ts search -q "automation" --limit 15 --format json', "ascendion-search"),
        ('bun run .agents/skills/ascendion-search/cli/src/cli.ts search -q "ai test" --limit 15 --format json', "ascendion-search"),
    ]

    raw_hits = []
    total_queries = len(queries)
    window_str = f"{jobage_days}d" if jobage_days > 0 else "all available"

    portal_queues: dict[str, list[str]] = {}
    for cmd, portal in queries:
        portal_queues.setdefault(portal, []).append(cmd)

    print(
        f"Executing {total_queries} search queries across {len(portal_queues)} portals in parallel "
        f"(1 worker/portal, jobage: {window_str})...",
        flush=True,
    )

    state_lock = threading.Lock()
    completed_counter = [0]

    def _run_portal_worker(portal: str, portal_cmds: list[str]) -> None:
        for cmd in portal_cmds:
            q_match = re.search(r'-q\s+"([^"]+)"', cmd)
            l_match = re.search(r'-l\s+"([^"]+)"', cmd)
            b_match = re.search(r'--board\s+([^\s]+)', cmd)
            c_match = re.search(r'-c\s+"([^"]+)"', cmd)

            summary_parts = []
            if q_match:
                summary_parts.append(f'q="{q_match.group(1)}"')
            if l_match:
                summary_parts.append(f'loc="{l_match.group(1)}"')
            if b_match:
                summary_parts.append(f'boards="{b_match.group(1)[:20]}..."')
            if c_match:
                summary_parts.append(f'cat="{c_match.group(1)}"')
            query_desc = " ".join(summary_parts) if summary_parts else cmd.split()[-1]

            code, stdout, stderr = run_cmd(cmd)
            if code != 0:
                err_msg = stderr.strip().replace("\n", " ")[:80]
                with state_lock:
                    completed_counter[0] += 1
                    idx = completed_counter[0]
                print(f"  [{idx:02d}/{total_queries:02d}] {portal:21} | {query_desc} -> FAILED ({err_msg})", flush=True)
                continue

            try:
                data = json.loads(stdout)
                batch_results = data.get("results", [])
                for r in batch_results:
                    r["_portal"] = portal
                with state_lock:
                    completed_counter[0] += 1
                    idx = completed_counter[0]
                    raw_hits.extend(batch_results)
                    tot = len(raw_hits)
                print(f"  [{idx:02d}/{total_queries:02d}] {portal:21} | {query_desc} -> OK (+{len(batch_results)} hits, {tot} total)", flush=True)
                if on_hits and batch_results:
                    on_hits(batch_results)
            except Exception as e:
                with state_lock:
                    completed_counter[0] += 1
                    idx = completed_counter[0]
                print(f"  [{idx:02d}/{total_queries:02d}] {portal:21} | {query_desc} -> JSON_ERR ({e})", flush=True)

    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, len(portal_queues))) as executor:
        futures = [executor.submit(_run_portal_worker, p, cmds) for p, cmds in portal_queues.items()]
        for fut in concurrent.futures.as_completed(futures):
            fut.result()

    print(f"Portal searches complete: collected {len(raw_hits)} total raw hits.", flush=True)
    return raw_hits


PORTAL_GROUPS = [
    ("relocateme-search", "Relocate.me", "Curated tech roles with employer relocation packages & visa sponsorship", "#1d4ed8", "#dbeafe"),
    ("japan-tech-search", "Japan Tech Direct", "Official portals: PayPay, Mercari, SmartNews, CADDi & Rakuten", "#b91c1c", "#fee2e2"),
    ("greenhouse-search", "Greenhouse Job Boards", "Tier-1 Tech, FinTech & High-Growth Companies", "#065f46", "#d1fae5"),
    ("ashby-search", "Ashby Job Boards", "Direct job boards: Air Apps, Linear, Sentry, Deel, Synthesia & Startups", "#9333ea", "#f3e8ff"),
    ("amazon-search", "Amazon Careers", "Official amazon.jobs portal: AWS, Prime Video, Devices & Payments", "#ff9900", "#fff7ed"),
    ("linkedin-search", "LinkedIn Network", "Direct postings across India, Remote, Singapore & Dubai", "#1e40af", "#dbeafe"),
    ("freehire-search", "Freehire ATS Aggregator", "Aggregated across 50+ ATS platforms (Ashby, Lever, Workday)", "#3730a3", "#e0e7ff"),
    ("tokyodev-search", "TokyoDev (Japan Tech)", "Positions in Tokyo/Japan welcoming abroad applications & visa sponsorship", "#92400e", "#fef3c7"),
    ("japandev-search", "Japan Dev (Curated Tech)", "Curated software engineering and QA roles in Japan with English support", "#86198f", "#fae8ff"),
    ("michaelpage-jp-search", "Michael Page Japan", "Bilingual Tech, QA & Software Engineering recruitment in Japan", "#0f766e", "#ccfbf1"),
    ("teksystems-jp-search", "TEKsystems Japan", "IT & QA staffing in Tokyo and Japan", "#0284c7", "#e0f2fe"),
    ("ascendion-search", "Ascendion Careers", "Official engineering portal: India, Remote & Global roles", "#047857", "#d1fae5"),
]


def format_board_badge(portal: str) -> str:
    portal_clean = (portal or "").lower().strip()
    for key, name, _, color, bg in PORTAL_GROUPS:
        if key == portal_clean:
            return (
                f'<span style="display:inline-block; padding: 2px 7px; border-radius: 4px; '
                f'font-size: 11px; font-weight: 700; color: {color}; background-color: {bg}; white-space: nowrap;">'
                f'{name}</span>'
            )
    fallback_name = portal_clean.replace("-search", "").capitalize() or "Portal"
    return (
        f'<span style="display:inline-block; padding: 2px 7px; border-radius: 4px; '
        f'font-size: 11px; font-weight: 700; color: #374151; background-color: #f3f4f6; white-space: nowrap;">'
        f'{fallback_name}</span>'
    )


def _render_job_table_rows(jobs: list[dict], start_idx: int = 1) -> str:
    rows = []
    for idx, j in enumerate(jobs, start_idx):
        fit_color = "#10b981" if j["fit"] == "high" else "#f59e0b" if j["fit"] == "medium" else "#6b7280" if j["fit"] == "low" else "#ef4444"
        fit_bg = "#ecfdf5" if j["fit"] == "high" else "#fffbeb" if j["fit"] == "medium" else "#f3f4f6" if j["fit"] == "low" else "#fee2e2"
        sal_text = f"<div style='font-size:12px; color:#059669; font-weight:600;'>{j.get('salary')}</div>" if j.get("salary") else ""
        spread_text = f"<div style='font-size:11px; color:#854d0e; background:#fef9c3; display:inline-block; padding:2px 6px; border-radius:4px; margin-top:3px;'>{j.get('mass_spread')}</div>" if j.get("mass_spread") else ""

        recruiter_link, peer_link = j["recruiter_url"], j["peer_url"]
        posted_date_display = format_display_date(j.get("date"))

        is_intl = is_international_role(j.get("location"))
        if not is_intl:
            visa_cell = (
                '<td style="padding: 12px 8px; vertical-align: top; text-align: center;">'
                '<span style="color: #94a3b8; font-size: 11px;">N/A (Domestic / Remote)</span>'
                '</td>'
            )
        else:
            v_status = j.get("visa_status", "unspecified")
            v_notes = j.get("visa_notes", "")
            notes_html = f"<div style='font-size: 10px; color: #475569; margin-top: 3px; max-width: 140px; line-height: 1.2;'>{v_notes}</div>" if v_notes else ""
            if v_status == "sponsored":
                visa_cell = (
                    f'<td style="padding: 12px 8px; vertical-align: top; text-align: center;">'
                    f'<span style="display:inline-block; padding: 2px 7px; border-radius: 4px; font-size: 11px; font-weight: 700; color: #065f46; background-color: #d1fae5;">✓ Provided</span>'
                    f'{notes_html}</td>'
                )
            elif v_status == "no_sponsorship":
                visa_cell = (
                    f'<td style="padding: 12px 8px; vertical-align: top; text-align: center;">'
                    f'<span style="display:inline-block; padding: 2px 7px; border-radius: 4px; font-size: 11px; font-weight: 700; color: #991b1b; background-color: #fee2e2;">✗ Not Provided</span>'
                    f'{notes_html}</td>'
                )
            else:
                visa_cell = (
                    f'<td style="padding: 12px 8px; vertical-align: top; text-align: center;">'
                    f'<span style="display:inline-block; padding: 2px 7px; border-radius: 4px; font-size: 11px; font-weight: 700; color: #854d0e; background-color: #fef9c3;">? Unspecified</span>'
                    f'<div style="font-size: 10px; color: #713f12; margin-top: 2px;">Check Company</div></td>'
                )

        rows.append(f"""
        <tr style="border-bottom: 1px solid #e5e7eb;">
          <td style="padding: 12px 8px; vertical-align: top; text-align: center; font-weight: 600; color: #4b5563;">{idx}</td>
          <td style="padding: 12px 8px; vertical-align: top; text-align: center;">
            <span style="display:inline-block; padding: 2px 8px; border-radius: 9999px; font-size: 11px; font-weight: 700; color: {fit_color}; background-color: {fit_bg}; text-transform: uppercase;">
              {j['fit']}
            </span>
          </td>
          <td style="padding: 12px 8px; vertical-align: top;">
            <div style="font-weight: 700; font-size: 14px; color: #111827;">
              <a href="{j['url']}" target="_blank" style="color: #2563eb; text-decoration: none;">{j['title']}</a>
            </div>
            <div style="font-size: 13px; color: #374151; margin-top: 2px; font-weight: 600;">{j['company']}</div>
            {sal_text}
            {spread_text}
            {f"<div style='font-size: 11px; color: #0284c7; margin-top: 4px; line-height: 1.3;'>💡 {j['match_reason']}</div>" if j.get("match_reason") else ""}
          </td>
          <td style="padding: 12px 8px; vertical-align: top; font-size: 12px; color: #4b5563;">
            <div>{j['location']}</div>
            <div style="font-size: 11px; color: #9ca3af; margin-top: 2px;">{posted_date_display}</div>
          </td>
          {visa_cell}
          <td style="padding: 12px 8px; vertical-align: top; font-size: 12px;">
            <div style="margin-bottom: 4px;">
              <a href="{recruiter_link}" target="_blank" style="color: #0284c7; text-decoration: none; font-size: 11px; font-weight: 600;">Recruiter</a>
            </div>
            <div>
              <a href="{peer_link}" target="_blank" style="color: #4f46e5; text-decoration: none; font-size: 11px; font-weight: 600;">Team Peer</a>
            </div>
          </td>
        </tr>
        """)
    return "".join(rows)


def build_email_html(
    jobs: list[dict],
    date_str: str,
    recruiter_posts: list[dict] | None = None,
    executive_summary: str = ""
) -> str:
    high_count = sum(1 for j in jobs if j["fit"] == "high")
    med_count = sum(1 for j in jobs if j["fit"] == "medium")
    low_count = sum(1 for j in jobs if j["fit"] == "low")
    total_count = len(jobs)

    # Portal distribution stats
    portal_counts = {}
    for j in jobs:
        p = j.get("_portal", "other")
        portal_counts[p] = portal_counts.get(p, 0) + 1

    pill_items = []
    for key, name, _, color, bg in PORTAL_GROUPS:
        cnt = portal_counts.get(key, 0)
        if cnt > 0:
            pill_items.append(
                f'<span style="display:inline-block; margin-right: 6px; margin-bottom: 6px; padding: 4px 10px; border-radius: 9999px; '
                f'font-size: 12px; font-weight: 700; color: {color}; background-color: {bg};">'
                f'{name}: {cnt}</span>'
            )

    # Highlights (Top 5 high match across all portals)
    highlights_html = []
    high_jobs = [j for j in jobs if j["fit"] == "high"][:5]
    for h in high_jobs:
        h_badge = format_board_badge(h.get("_portal"))
        reason_text = h.get("match_reason") or ""
        reason_div = f'<div style="font-size: 12px; color: #334155; margin-top: 4px; line-height: 1.4;">💡 {reason_text}</div>' if reason_text else ""
        highlights_html.append(f"""
        <div style="background-color: #f8fafc; border-left: 4px solid #2563eb; padding: 12px 16px; margin-bottom: 12px; border-radius: 0 8px 8px 0;">
          <div style="font-weight: 700; font-size: 14px; color: #0f172a;">
            <a href="{h['url']}" target="_blank" style="color: #2563eb; text-decoration: none;">{h['title']} @ {h['company']}</a>
            <span style="margin-left: 6px;">{h_badge}</span>
            <span style="font-size: 12px; font-weight: 400; color: #64748b; margin-left: 6px;">({h['location']})</span>
          </div>
          {reason_div}
          <div style="margin-top: 6px; font-size: 11px;">
            <a href="{h['recruiter_url']}" target="_blank" style="color: #0284c7; text-decoration: underline; margin-right: 12px;">Find Recruiter on LinkedIn</a>
            <a href="{h['peer_url']}" target="_blank" style="color: #4f46e5; text-decoration: underline;">Find Team Peers</a>
          </div>
        </div>
        """)

    # Render Portal Sections with Headings
    portal_sections_html = []
    assigned_portals = set()

    for p_key, p_name, p_desc, p_color, p_bg in PORTAL_GROUPS:
        p_jobs = [j for j in jobs if j.get("_portal") == p_key]
        if not p_jobs:
            continue
        assigned_portals.add(p_key)

        table_rows = _render_job_table_rows(p_jobs)
        portal_sections_html.append(f"""
        <div style="margin-top: 28px;">
          <div style="border-bottom: 2px solid {p_color}; padding-bottom: 6px; margin-bottom: 12px;">
            <h2 style="font-size: 16px; font-weight: 800; color: #0f172a; margin: 0; display: inline-block;">
              {p_name}
            </h2>
            <span style="margin-left: 8px; font-size: 11px; font-weight: 700; color: {p_color}; background-color: {p_bg}; padding: 2px 8px; border-radius: 9999px;">
              {len(p_jobs)} {'role' if len(p_jobs) == 1 else 'roles'}
            </span>
            <div style="font-size: 12px; color: #64748b; margin-top: 3px;">
              {p_desc}
            </div>
          </div>
          <div style="width: 100%; overflow-x: auto; -webkit-overflow-scrolling: touch; margin-top: 8px;">
            <table style="width: 100%; min-width: 680px; border-collapse: collapse; text-align: left;">
              <thead>
                <tr style="background-color: #f8fafc; border-bottom: 2px solid #e2e8f0; font-size: 11px; color: #475569; text-transform: uppercase;">
                  <th style="padding: 10px 8px; width: 30px; text-align: center;">#</th>
                  <th style="padding: 10px 8px; width: 65px; text-align: center;">Fit</th>
                  <th style="padding: 10px 8px;">Role & Company</th>
                  <th style="padding: 10px 8px; width: 130px;">Location</th>
                  <th style="padding: 10px 8px; width: 125px; text-align: center;">Relocation / Visa</th>
                  <th style="padding: 10px 8px; width: 95px;">Referrals</th>
                </tr>
              </thead>
              <tbody>
                {table_rows}
              </tbody>
            </table>
          </div>
        </div>
        """)

    # Remaining jobs from any unlisted portal
    other_jobs = [j for j in jobs if j.get("_portal") not in assigned_portals]
    if other_jobs:
        table_rows = _render_job_table_rows(other_jobs)
        portal_sections_html.append(f"""
        <div style="margin-top: 28px;">
          <div style="border-bottom: 2px solid #4b5563; padding-bottom: 6px; margin-bottom: 12px;">
            <h2 style="font-size: 16px; font-weight: 800; color: #0f172a; margin: 0; display: inline-block;">
              Additional Portals & Direct Opportunities
            </h2>
            <span style="margin-left: 8px; font-size: 11px; font-weight: 700; color: #374151; background-color: #f3f4f6; padding: 2px 8px; border-radius: 9999px;">
              {len(other_jobs)} roles
            </span>
          </div>
          <div style="width: 100%; overflow-x: auto; -webkit-overflow-scrolling: touch; margin-top: 8px;">
            <table style="width: 100%; min-width: 680px; border-collapse: collapse; text-align: left;">
              <thead>
                <tr style="background-color: #f8fafc; border-bottom: 2px solid #e2e8f0; font-size: 11px; color: #475569; text-transform: uppercase;">
                  <th style="padding: 10px 8px; width: 30px; text-align: center;">#</th>
                  <th style="padding: 10px 8px; width: 65px; text-align: center;">Fit</th>
                  <th style="padding: 10px 8px;">Role & Company</th>
                  <th style="padding: 10px 8px; width: 130px;">Location</th>
                  <th style="padding: 10px 8px; width: 125px; text-align: center;">Relocation / Visa</th>
                  <th style="padding: 10px 8px; width: 95px;">Referrals</th>
                </tr>
              </thead>
              <tbody>
                {table_rows}
              </tbody>
            </table>
          </div>
        </div>
        """)

    pills_html = f'<div style="margin-bottom: 20px;">{"".join(pill_items)}</div>' if pill_items else ''
    sections_html = "".join(portal_sections_html) if portal_sections_html else '<p style="color: #64748b; font-size: 13px;">No new matching roles detected in this run.</p>'

    body = f"""
    <!DOCTYPE html>
    <html>
    <head>
      <meta charset="utf-8">
      <meta name="viewport" content="width=device-width, initial-scale=1.0">
      <title>Job Digest: {total_count} {'opportunity' if total_count == 1 else 'opportunities'} • {date_str}</title>
      <style>
        @media only screen and (max-width: 600px) {{
          body {{
            padding: 8px !important;
          }}
          .digest-card {{
            border-radius: 8px !important;
          }}
          .digest-header {{
            padding: 14px 16px !important;
          }}
          .digest-content {{
            padding: 14px 12px !important;
          }}
        }}
      </style>
    </head>
    <body style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; background-color: #f3f4f6; margin: 0; padding: 16px; -webkit-text-size-adjust: 100%;">
      <div class="digest-card" style="max-width: 850px; margin: 0 auto; background-color: #ffffff; border-radius: 12px; box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1);">
        
        <!-- Header -->
        <div class="digest-header" style="background: linear-gradient(135deg, #1e293b 0%, #0f172a 100%); padding: 18px 24px; color: #ffffff; border-radius: 12px 12px 0 0;">
          <h1 style="margin: 0; font-size: 18px; font-weight: 700; color: #ffffff;">
            Jobs Found {total_count} - {high_count} high match, {med_count} medium match{f", {low_count} low match" if low_count else ""}
          </h1>
        </div>

        <!-- Content Container -->
        <div class="digest-content" style="padding: 24px;">

          {f'''
          <!-- AI Executive Briefing -->
          <div style="background: linear-gradient(135deg, #f0fdf4 0%, #ecfdf5 100%); border: 1px solid #bbf7d0; border-left: 4px solid #16a34a; border-radius: 8px; padding: 14px 18px; margin-bottom: 20px;">
            <div style="font-size: 11px; font-weight: 800; color: #15803d; text-transform: uppercase; letter-spacing: 0.05em; margin-bottom: 4px;">
              AI Alignment & Career Advisory • Gemini
            </div>
            <div style="font-size: 13px; color: #166534; line-height: 1.5; font-weight: 500;">
              {executive_summary}
            </div>
          </div>
          ''' if executive_summary else ''}

          <!-- Portal Breakdown Summary -->
          {pills_html}

          {f'<!-- Highlights --><h2 style="font-size: 16px; font-weight: 700; color: #1e293b; margin-top: 0; margin-bottom: 12px;">Top High-Match Opportunities</h2>{"".join(highlights_html)}' if highlights_html else ''}

          <!-- Portal Opportunities with Headings -->
          {sections_html}

          {_render_recruiter_posts_section(recruiter_posts) if recruiter_posts else ''}

          <!-- Footer note -->
          <div style="margin-top: 32px; padding: 16px; background-color: #f8fafc; border-radius: 8px; font-size: 12px; color: #64748b; line-height: 1.5;">
            <strong>Next steps:</strong> Open your workspace and type <code>/apply &lt;Company&gt; &lt;Role&gt;</code> to tailor a 2-page LaTeX CV and targeted cover letter with verified grounding.
          </div>
        </div>
      </div>
    </body>
    </html>
    """
    return body


def _render_recruiter_posts_section(posts: list[dict]) -> str:
    p_rows = []
    for idx, p in enumerate(posts, 1):
        email_tags = "".join(
            f"<div style='margin-bottom: 2px;'><a href='mailto:{em}' style='color: #0284c7; font-size: 11px; text-decoration: none; font-weight: 600;'>{em}</a></div>"
            for em in p.get("emails", [])
        ) or "<span style='color: #9ca3af; font-size: 11px;'>Via link</span>"

        links_tags = []
        for jl in p.get("job_links", [])[:2]:
            domain = urllib.parse.urlparse(jl).netloc or "Job Link"
            links_tags.append(
                f"<div style='margin-bottom: 2px;'><a href='{jl}' target='_blank' style='color: #2563eb; font-size: 11px; text-decoration: underline; font-weight: 600;'>Apply ({domain})</a></div>"
            )
        if p.get("post_url"):
            links_tags.append(
                f"<div><a href='{p['post_url']}' target='_blank' style='color: #64748b; font-size: 10px; text-decoration: underline;'>Post on LinkedIn</a></div>"
            )
        links_cell = "".join(links_tags) or "—"

        p_rows.append(f"""
        <tr style="border-bottom: 1px solid #e5e7eb;">
          <td style="padding: 10px 8px; vertical-align: top; text-align: center; font-weight: 600; color: #4b5563;">{idx}</td>
          <td style="padding: 10px 8px; vertical-align: top;">
            <div style="font-weight: 700; font-size: 13px; color: #111827;">{p['title']}</div>
            <div style="font-size: 11px; color: #4b5563; margin-top: 1px; font-weight: 600;">by {p['author']}</div>
            <div style="font-size: 11px; color: #6b7280; margin-top: 4px; line-height: 1.4;">{p['snippet']}</div>
          </td>
          <td style="padding: 10px 8px; vertical-align: top;">
            {email_tags}
          </td>
          <td style="padding: 10px 8px; vertical-align: top;">
            {links_cell}
          </td>
        </tr>
        """)

    return f"""
    <!-- Recruiter Posts Section -->
    <h2 style="font-size: 16px; font-weight: 700; color: #1e293b; margin-top: 32px; margin-bottom: 6px;">
      Direct Recruiter Hiring Posts on LinkedIn ({len(posts)})
    </h2>
    <p style="font-size: 12px; color: #64748b; margin-top: 0; margin-bottom: 12px;">
      Direct opportunities shared by recruiters & engineering leaders with HR contact emails and direct application links (WhatsApp & Telegram groups strictly excluded).
    </p>
    <div style="width: 100%; overflow-x: auto; -webkit-overflow-scrolling: touch; margin-top: 8px;">
      <table style="width: 100%; min-width: 600px; border-collapse: collapse; text-align: left;">
        <thead>
          <tr style="background-color: #f1f5f9; border-bottom: 2px solid #e2e8f0; font-size: 12px; color: #475569; text-transform: uppercase;">
            <th style="padding: 10px 8px; width: 30px; text-align: center;">#</th>
            <th style="padding: 10px 8px;">Role & Recruiter</th>
            <th style="padding: 10px 8px; width: 170px;">HR Contact Email</th>
            <th style="padding: 10px 8px; width: 140px;">Links</th>
          </tr>
        </thead>
        <tbody>
          {"".join(p_rows)}
        </tbody>
      </table>
    </div>
    """


def build_markdown_report(
    email_jobs: list[dict],
    processed_jobs: list[dict],
    date_display: str,
    window_disp: str,
    executive_summary: str = "",
) -> str:
    high_jobs = [j for j in email_jobs if j.get("fit") == "high"]
    med_jobs = [j for j in email_jobs if j.get("fit") == "medium"]
    low_jobs = [j for j in email_jobs if j.get("fit") == "low"]
    rejected_count = len([j for j in processed_jobs if j.get("fit") == "reject"])

    lines = [
        "# Daily SDET & Test Automation Job Digest",
        f"**Date:** {date_display} | **Window:** {window_disp} | **Total Opportunities Found:** {len(email_jobs)}",
        f"- **High Fit:** {len(high_jobs)} roles",
        f"- **Medium Fit:** {len(med_jobs)} roles",
        f"- **Low Fit:** {len(low_jobs)} roles",
        f"- **Trashed / Discarded:** {rejected_count} roles",
        "",
        "## Executive Summary",
        f"> {executive_summary or 'AI Alignment & Career Advisory • Gemini'}",
        "",
    ]

    def _render_section(title: str, items: list[dict]):
        if not items:
            return
        lines.append(f"## {title} ({len(items)})\n")
        for idx, j in enumerate(items, 1):
            t = j.get("title") or "Unknown Title"
            u = j.get("url") or "#"
            c = j.get("company") or "Unknown Company"
            loc = j.get("location") or "Unspecified"
            dt = format_display_date(j.get("date") or j.get("posted_date"))
            visa = j.get("visa_status", "Unspecified").replace("_", " ").title()
            rationale = j.get("match_rationale") or j.get("fit_reason") or ""

            lines.append(f"### {idx}. [{t}]({u})")
            lines.append(f"- **Company:** {c}")
            lines.append(f"- **Location:** {loc} | **Posted:** {dt}")
            lines.append(f"- **Visa Status:** {visa}")
            if rationale:
                lines.append(f"- **Match Rationale:** {rationale}")

            c_query = urllib.parse.quote_plus(c)
            t_first = (t.split()[0] if t.split() else "QA").upper()
            t_query = urllib.parse.quote_plus(f"{c} {t_first}")
            recruiter_url = f"https://www.linkedin.com/search/results/people/?keywords={c_query}+recruiter&origin=GLOBAL_SEARCH_HEADER"
            peer_url = f"https://www.linkedin.com/search/results/people/?keywords={t_query}&origin=GLOBAL_SEARCH_HEADER"
            lines.append(f"- **Referral Search:** [LinkedIn Recruiter]({recruiter_url}) | [Team Peer]({peer_url})")
            lines.append("")

    _render_section("🟢 High Match Roles (Top Priority - Direct Profile Alignment)", high_jobs)
    _render_section("🟡 Medium Match Roles (Adjacent & Welcomed Match)", med_jobs)
    _render_section("⚪ Low Match Roles (Weak Relevance)", low_jobs)

    return "\n".join(lines)


def send_email(subject: str, html_content: str, recipient: str) -> bool:
    gmail_user = os.environ.get("GMAIL_USER", DEFAULT_EMAIL)
    gmail_pass = os.environ.get("GMAIL_APP_PASSWORD", "").strip()

    if not gmail_pass:
        print("Warning: GMAIL_APP_PASSWORD environment variable not set. Email cannot be sent.", file=sys.stderr)
        return False

    msg = email.mime.multipart.MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = f"Job Application Assistant <{gmail_user}>"
    msg["To"] = recipient

    # Add HTML part
    part_html = email.mime.text.MIMEText(html_content, "html", "utf-8")
    msg.attach(part_html)

    try:
        print(f"Connecting to smtp.gmail.com:587 as {gmail_user}...", flush=True)
        with smtplib.SMTP("smtp.gmail.com", 587) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(gmail_user, gmail_pass)
            server.sendmail(gmail_user, [recipient], msg.as_string())
        print(f"Success! Daily digest email delivered to {recipient}.", flush=True)
        return True
    except Exception as e:
        print(f"Failed to send email: {e}", file=sys.stderr, flush=True)
        return False


def main():
    default_jobage = int(os.environ.get("JOBAGE", "1"))
    parser = argparse.ArgumentParser(description="Daily Job Digest and Email Sender")
    parser.add_argument("--jobage", type=int, default=default_jobage, help=f"Job recency in days (default: {default_jobage} or $JOBAGE)")
    parser.add_argument("--dry-run", action="store_true", help="Generate report without sending email")
    parser.add_argument("--email", default=DEFAULT_EMAIL, help="Recipient email address")
    parser.add_argument("--always-send", action="store_true", default=True, help="Send email even if zero jobs found")
    args = parser.parse_args()

    now = datetime.now()
    today_iso = now.strftime("%Y-%m-%d")
    today_display = now.strftime("%d-%m-%Y")
    window_disp = f"{args.jobage} day(s)" if args.jobage > 0 else "all available"
    print(f"=== Starting Daily Job Digest: {today_display} (Window: {window_disp}) ===", flush=True)

    seen_entries, existing_urls, existing_companies_titles, existing_norm_pairs, tracker_norm_pairs = load_seen_and_tracker()
    print(f"Loaded {len(seen_entries)} seen jobs from state, {len(existing_norm_pairs)} unique tracked roles.", flush=True)

    # Pipelined deduplication & detail fetching while searches run concurrently across portals
    dedup_lock = threading.Lock()
    candidates = []
    groups = {}
    seen_this_run_urls = set()
    seen_this_run_norm_pairs = set()
    skipped_too_old = [0]
    detail_futures = {}

    with (
        concurrent.futures.ThreadPoolExecutor(max_workers=2) as linkedin_detail_exec,
        concurrent.futures.ThreadPoolExecutor(max_workers=8) as other_detail_exec,
    ):
        def _on_search_hits(batch_hits: list[dict]) -> None:
            to_fetch = []
            with dedup_lock:
                for hit in batch_hits:
                    raw_url = (hit.get("url") or "").strip()
                    c_url = clean_url(raw_url)
                    if not raw_url or c_url in seen_this_run_urls or raw_url in existing_urls or c_url in existing_urls:
                        continue

                    raw_date = hit.get("date") or hit.get("posted_date") or ""
                    if is_posting_too_old(raw_date, max_days=args.jobage):
                        skipped_too_old[0] += 1
                        continue

                    c = hit.get("company") or ""
                    t = hit.get("title") or ""

                    # Exclude Reddit per user request
                    if c.lower().strip() == "reddit" or "reddit" in raw_url.lower():
                        continue

                    norm_c = normalize_company(c)
                    norm_t = normalize_title(t)
                    norm_pair = (norm_c, norm_t)

                    # Check existing database & tracker
                    if norm_pair in existing_norm_pairs or norm_pair in tracker_norm_pairs:
                        continue
                    if (c.lower().strip(), t.lower().strip()) in existing_companies_titles:
                        continue

                    seen_this_run_urls.add(c_url)
                    seen_this_run_urls.add(raw_url)

                    # Group cross-listings across portals/locations
                    groups.setdefault(norm_pair, []).append(hit)
                    if norm_pair in seen_this_run_norm_pairs:
                        continue

                    seen_this_run_norm_pairs.add(norm_pair)
                    candidates.append(hit)
                    to_fetch.append(hit)

            for hit in to_fetch:
                if len(hit.get("description") or "") > 200:
                    continue
                if assess_fit(
                    hit.get("title") or "",
                    hit.get("company") or "",
                    "",
                    hit.get("tags") or [],
                    location=hit.get("location") or "",
                    portal=hit.get("_portal") or "",
                ) == "reject":
                    continue
                exec_pool = linkedin_detail_exec if hit.get("_portal") == "linkedin-search" else other_detail_exec
                fut = exec_pool.submit(fetch_single_job_detail, hit)
                with dedup_lock:
                    detail_futures[id(hit)] = fut

        raw_hits = run_all_searches(jobage_days=args.jobage, on_hits=_on_search_hits)
        print(f"Collected {len(raw_hits)} search hits across portal CLIs.", flush=True)
        print(
            f"Found {len(candidates)} unique candidate roles ({len(raw_hits) - len(candidates)} discarded/grouped: "
            f"{skipped_too_old[0]} older than {args.jobage}d, remainder duplicates/seen).",
            flush=True,
        )

        # Wait for any remaining pipelined detail fetches to finish
        pending_count = sum(1 for f in detail_futures.values() if not f.done())
        if detail_futures:
            print(f"Waiting for remaining pipelined detail fetches ({pending_count}/{len(detail_futures)} still in-flight)...", flush=True)
            for idx_f, fut in enumerate(concurrent.futures.as_completed(detail_futures.values()), 1):
                try:
                    fut.result()
                except Exception:
                    pass
            fetched_count = sum(1 for j in candidates if len(j.get("description") or "") > 50)
            print(f"Successfully retrieved full descriptions for {fetched_count}/{len(candidates)} candidate postings.", flush=True)

    # Consolidate cross-postings metadata
    consolidated = []
    for key, items in groups.items():
        primary = items[0]
        portals = list(dict.fromkeys([x.get("_portal") for x in items if x.get("_portal")]))
        locs = list(dict.fromkeys([x.get("location") for x in items if x.get("location")]))

        if len(portals) > 1:
            primary["mass_spread"] = f"cross-listed on {', '.join(portals)}"
        elif len(locs) > 1:
            primary["mass_spread"] = f"posted in {len(locs)} locations"
        consolidated.append(primary)

    print(f"Consolidated into {len(consolidated)} candidate roles.", flush=True)

    # Score and enrich
    print(f"Enriching metadata (visa policy lookup, referral URL generation) for {len(consolidated)} candidate roles...", flush=True)
    processed_jobs = []
    for j in consolidated:
        title = j.get("title") or "Unknown"
        company = j.get("company") or "Unknown"
        location = j.get("location") or "Remote / Unspecified"
        url = j.get("url") or ""
        tags = j.get("tags") or []
        desc = j.get("description") or ""

        portal = j.get("_portal") or ""
        visa_status = check_visa_sponsorship(title, desc, tags, portal=portal)
        visa_notes = ""
        relocation_status = check_relocation_support(title, desc, tags)
        is_intl = is_international_role(location)

        # For international roles, consult company visa research cache & registry
        if is_intl:
            comp_policy = lookup_company_visa_policy(company, location)
            if visa_status == "unspecified":
                if comp_policy.get("visa_sponsorship") == "provided":
                    visa_status = "sponsored"
                    visa_notes = comp_policy.get("notes", "")
                elif comp_policy.get("visa_sponsorship") == "not_provided":
                    visa_status = "no_sponsorship"
                    visa_notes = comp_policy.get("notes", "")
            elif visa_status == "sponsored" and not visa_notes:
                visa_notes = comp_policy.get("notes", "")
            if relocation_status == "unspecified":
                relocation_status = comp_policy.get("relocation_support", "provided" if visa_status == "sponsored" else "unspecified")

        # Initial profile fit evaluation (heuristic scoring grounded in candidate profile)
        fit = assess_fit(title, company, desc, tags, location=location, portal=portal, relocation_status=relocation_status)
        j["fit"] = fit
        recruiter_url, peer_url = generate_referral_links(company, title)
        j["match_reason"] = ""
        if j.get("is_active") is False:
            j["fit"] = "reject"
            j["match_reason"] = "Role is closed / expired on portal."
        elif j["fit"] == "reject" and is_intl and relocation_status != "provided":
            j["match_reason"] = "International low-fit role without provided relocation support."
        j["visa_status"] = visa_status
        j["visa_notes"] = visa_notes
        j["relocation_status"] = relocation_status
        j["recruiter_url"] = recruiter_url
        j["peer_url"] = peer_url
        processed_jobs.append(j)

    # LLM Enrichment pass (evaluates fit, extracts match reasons, and creates executive briefing)
    # Only send viable candidates to Gemini (skip already rejected deal-breakers to save quota & avoid LLM overrides)
    candidates_for_llm = [j for j in processed_jobs if j.get("fit") != "reject"]
    already_rejected = [j for j in processed_jobs if j.get("fit") == "reject"]
    print(f"Sending {len(candidates_for_llm)} viable jobs to Gemini for enrichment (skipping {len(already_rejected)} pre-rejected deal-breakers)...", flush=True)

    enriched_candidates, executive_summary = enrich_jobs_with_llm(candidates_for_llm)
    processed_jobs = enriched_candidates + already_rejected

    high_count = sum(1 for j in processed_jobs if j.get("fit") == "high")
    med_count = sum(1 for j in processed_jobs if j.get("fit") == "medium")
    low_count = sum(1 for j in processed_jobs if j.get("fit") == "low")
    reject_count = sum(1 for j in processed_jobs if j.get("fit") == "reject")
    print(f"Fit evaluation complete: {high_count} High, {med_count} Medium, {low_count} Low, {reject_count} Trashed/Rejected openings.", flush=True)

    # Update persistent state with final fit and match reasons
    for j in processed_jobs:
        company_val = j.get("company") or ""
        title_val = j.get("title") or ""
        url_val = j.get("url") or ""
        canonical_key = make_key(company_val, title_val, url_val)
        seen_entries[canonical_key] = {
            "title": j.get("title"),
            "company": j.get("company"),
            "location": j.get("location"),
            "url": j.get("url"),
            "first_seen": today_iso,
            "posted_date": j.get("date") or today_iso,
            "deadline": j.get("deadline"),
            "fit": j["fit"],
            "match_reason": j.get("match_reason") or "",
            "visa_sponsorship": j["visa_status"],
            "visa_notes": j["visa_notes"],
            "relocation_support": j["relocation_status"],
            "status": "new",
            "portal": j.get("_portal", "unknown"),
            "source": "cli"
        }
        if url_val:
            existing_urls.add(url_val)
        existing_companies_titles.add((company_val.lower().strip(), title_val.lower().strip()))

    # Sort High fit first, then Medium, then Low, then Reject
    fit_priority = {"high": 0, "medium": 1, "low": 2, "reject": 3}
    processed_jobs.sort(key=lambda x: fit_priority.get(x["fit"], 4))

    # Save state (all new jobs, including low and reject, are recorded so they never resurface)
    if not args.dry_run:
        seen_entries, pruned_count = prune_old_seen_jobs(seen_entries, max_age_days=7)
        if pruned_count > 0:
            print(f"Pruned {pruned_count} entries older than 7 days from state.", flush=True)
        SEEN_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(SEEN_PATH, "w", encoding="utf-8") as f:
            json.dump({"seen": seen_entries}, f, indent=2, ensure_ascii=False)
        print(f"Updated {SEEN_PATH} with {len(processed_jobs)} new entries ({len(seen_entries)} total active entries retained).", flush=True)
    else:
        print(f"Dry run: {len(processed_jobs)} entries detected; {SEEN_PATH} was NOT modified.", flush=True)

    # Filter for email: high, medium, and low fit jobs. Rejects go into trash.
    # Exclude international roles ONLY if visa sponsorship is explicitly not provided.
    email_jobs = []
    for j in processed_jobs:
        if j.get("fit") == "reject":
            continue
        loc = j.get("location") or ""
        if is_international_role(loc) and j.get("visa_status") == "no_sponsorship":
            continue
        email_jobs.append(j)
    print(f"Digest email candidate count: {len(email_jobs)} (trashed {len(processed_jobs) - len(email_jobs)} rejected or strictly unsponsored roles).", flush=True)

    # Generate HTML
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    recruiter_posts = []
    if ENABLE_LINKEDIN_POSTS:
        print("Checking for recruiter hiring posts on LinkedIn...", flush=True)
        try:
            recruiter_posts = find_linkedin_post_opportunities(max_posts=10)
            print(f"Found {len(recruiter_posts)} direct recruiter hiring posts on LinkedIn.", flush=True)
        except Exception as e:
            print(f"Warning: Failed to fetch LinkedIn recruiter posts: {e}", file=sys.stderr)
            recruiter_posts = []

    short_date = f"{now.day}- {now.strftime('%b')}"
    html_content = build_email_html(email_jobs, short_date, recruiter_posts, executive_summary=executive_summary)

    preview_path = REPORTS_DIR / "daily-job-digest-latest.html"
    preview_path.write_text(html_content, encoding="utf-8")
    print(f"Saved HTML preview to {preview_path}", flush=True)

    md_report = build_markdown_report(email_jobs, processed_jobs, today_display, window_disp, executive_summary)
    md_path = REPORTS_DIR / f"daily_job_digest_{today_iso}.md"
    md_path.write_text(md_report, encoding="utf-8")
    print(f"Saved Markdown report to {md_path}", flush=True)

    # Dispatch email
    if args.dry_run:
        print("Dry run requested; email was NOT sent.", flush=True)
        return

    if not email_jobs and not recruiter_posts and not args.always_send:
        print("Zero high/medium jobs and zero posts found, and --always-send is false; skipping email.", flush=True)
        return

    opp_label = "opportunity" if len(email_jobs) == 1 else "opportunities"
    subject = f"Job Digest: {len(email_jobs)} {opp_label} • {short_date}"
    send_email(subject, html_content, args.email)


if __name__ == "__main__":
    main()
