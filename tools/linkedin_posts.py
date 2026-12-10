#!/usr/bin/env python3
"""LinkedIn Posts Opportunity Finder.

Discovers hiring opportunities posted by recruiters, hiring managers, and founders on LinkedIn:
- Extracts HR / recruiter contact emails
- Extracts direct job links (e.g. Greenhouse, Lever, Ashby, company career portals)
- Strictly excludes spam WhatsApp group links (wa.me, chat.whatsapp.com) and Telegram channels (t.me)
- Tracks seen post IDs in job_scraper/seen_posts.json to prevent repeats
- Supports logged-in session via LINKEDIN_LI_AT environment variable / GitHub secret
  with automatic fallback to Google/Web X-Ray search.
"""

from __future__ import annotations

import json
import os
import re
import sys
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
SEEN_POSTS_PATH = ROOT / "job_scraper" / "seen_posts.json"

EMAIL_REGEX = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
URL_REGEX = re.compile(r"https?://[^\s\"'<>]+", re.IGNORECASE)

# Domains strictly excluded as requested by user
EXCLUDED_LINK_DOMAINS = [
    "whatsapp.com",
    "wa.me",
    "telegram.me",
    "t.me",
    "telegram.org",
    "instagram.com",
    "facebook.com",
    "twitter.com",
    "x.com",
    "youtube.com",
    "youtu.be",
]


def load_seen_posts() -> set[str]:
    if not SEEN_POSTS_PATH.exists():
        return set()
    try:
        data = json.loads(SEEN_POSTS_PATH.read_text(encoding="utf-8"))
        return set(data.get("seen_post_ids", []))
    except Exception:
        return set()


def save_seen_posts(seen_ids: set[str]) -> None:
    SEEN_POSTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    SEEN_POSTS_PATH.write_text(
        json.dumps({"seen_post_ids": sorted(list(seen_ids))}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


def filter_clean_job_links(urls: list[str]) -> list[str]:
    """Filter out WhatsApp, Telegram, social media links, keeping legitimate job links."""
    clean = []
    for u in urls:
        u_clean = u.rstrip(".,;!)]}\"'")
        lower_u = u_clean.lower()

        # Check exclusions
        if any(bad in lower_u for bad in EXCLUDED_LINK_DOMAINS):
            continue

        # Skip generic LinkedIn URLs like home page or login
        if lower_u in [
            "https://www.linkedin.com",
            "https://linkedin.com",
            "https://www.linkedin.com/",
            "https://linkedin.com/",
        ]:
            continue

        clean.append(u_clean)

    # Deduplicate while preserving order
    return list(dict.fromkeys(clean))


def extract_post_entities(text: str) -> tuple[list[str], list[str]]:
    """Extract (emails, clean_job_links) from post text."""
    raw_emails = EMAIL_REGEX.findall(text)
    # Filter false-positive emails like file extensions or dummy addresses
    emails = []
    for e in raw_emails:
        e_lower = e.lower()
        if not any(e_lower.endswith(ext) for ext in [".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg"]):
            if "example.com" not in e_lower and "domain.com" not in e_lower:
                emails.append(e)
    emails = list(dict.fromkeys(emails))

    raw_urls = URL_REGEX.findall(text)
    job_links = filter_clean_job_links(raw_urls)

    return emails, job_links


def search_posts_authenticated(li_at: str, keyword: str = "SDET hiring", limit: int = 15) -> list[dict[str, Any]]:
    """Search LinkedIn posts using logged-in session cookie li_at."""
    print(f"Searching LinkedIn posts via authenticated session (query: '{keyword}')...")

    # Voyager Search URL
    query_params = {
        "keywords": keyword,
        "origin": "GLOBAL_SEARCH_HEADER",
        "sortBy": "date_posted",
    }
    encoded_query = urllib.parse.urlencode(query_params)
    url = f"https://www.linkedin.com/voyager/api/graphql?variables=(keywords:{urllib.parse.quote(keyword)},query:(flagshipSearchIntent:SEARCH_SRP,queryParameters:List((key:resultType,value:List(CONTENT)),(key:sortBy,value:List(date_posted)))))&&queryId=voyagerSearchDashClusters.b8a1c97a4a81e9f1a0b5f1f1d1e4c9a1"

    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Accept": "application/vnd.linkedin.normalized+json+2.1",
        "csrf-token": "ajax:none",
        "Cookie": f"li_at={li_at.strip()}; JSESSIONID=\"ajax:none\"",
        "x-restli-protocol-version": "2.0.0",
    }

    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="ignore"))
            # Parse voyager elements
            posts = []
            for item in data.get("included", []):
                if item.get("$type") == "com.linkedin.voyager.dash.feed.Update":
                    commentary = item.get("commentary", {}).get("text", {}).get("text", "")
                    urn = item.get("urn", "")
                    if commentary:
                        posts.append({
                            "id": urn,
                            "text": commentary,
                            "url": f"https://www.linkedin.com/feed/update/{urn}" if urn else "",
                            "author": "LinkedIn Recruiter",
                        })
            return posts[:limit]
    except Exception as e:
        print(f"Warning: Authenticated LinkedIn Voyager search failed: {e}", file=sys.stderr)
        return []


def search_posts_web(keywords: list[str]) -> list[dict[str, Any]]:
    """Search public LinkedIn posts using Web/Bing/Google search index without login."""
    found_posts = []

    for kw in keywords:
        query = f'site:linkedin.com/posts "{kw}" ("hiring" OR "send resume" OR "email" OR "apply")'
        search_url = f"https://www.bing.com/search?q={urllib.parse.quote(query)}"
        headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        }
        req = urllib.request.Request(search_url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=12) as resp:
                raw_html = resp.read().decode("utf-8", errors="ignore")

            blocks = re.findall(r'<li class=\"b_algo\"[\s\S]*?</li>', raw_html)
            for b in blocks:
                m_link = re.search(r'https://[a-z]{2,3}\.linkedin\.com/posts/[^\s\"&]+', b)
                if not m_link:
                    continue
                post_url = m_link.group(0).split("?")[0]

                # Extract title and snippet
                title_match = re.search(r'<h2><a[^>]*>(.*?)</a>', b)
                snippet_match = re.search(r'<p[^>]*>(.*?)</p>', b)

                title_text = re.sub(r'<[^>]+>', '', title_match.group(1)) if title_match else ""
                snippet_text = re.sub(r'<[^>]+>', '', snippet_match.group(1)) if snippet_match else ""
                full_text = f"{title_text} {snippet_text}".strip()

                found_posts.append({
                    "id": post_url,
                    "url": post_url,
                    "title": title_text,
                    "text": full_text,
                    "author": title_text.split(" - ")[0] if " - " in title_text else "LinkedIn Recruiter",
                })
        except Exception as e:
            print(f"Warning: Web search for '{kw}' encountered error: {e}", file=sys.stderr)

    return found_posts


def find_linkedin_post_opportunities(max_posts: int = 15) -> list[dict[str, Any]]:
    """Discover fresh hiring posts on LinkedIn with HR emails or clean job links."""
    seen_ids = load_seen_posts()
    li_at = os.environ.get("LINKEDIN_LI_AT", "").strip()

    raw_candidates = []

    # 1. Try authenticated session if LINKEDIN_LI_AT is present
    if li_at:
        auth_posts = search_posts_authenticated(li_at, keyword="SDET hiring")
        if not auth_posts:
            auth_posts = search_posts_authenticated(li_at, keyword="QA Automation hiring")
        raw_candidates.extend(auth_posts)

    # 2. Also run web search for broad recruiter discovery
    web_keywords = ["SDET", "QA Automation Engineer", "Software Engineer in Test"]
    web_posts = search_posts_web(web_keywords)
    raw_candidates.extend(web_posts)

    processed_posts: list[dict[str, Any]] = []

    for post in raw_candidates:
        post_id = post.get("id") or post.get("url")
        if not post_id or post_id in seen_ids:
            continue

        text = post.get("text", "")
        emails, job_links = extract_post_entities(text)

        # Must have either a valid HR email OR a clean job application link
        if not emails and not job_links:
            continue

        # Extract role or summary
        title = post.get("title") or ""
        if not title:
            lines = [l.strip() for l in text.split("\n") if l.strip()]
            title = lines[0][:80] if lines else "Hiring Announcement"

        # Check fit
        lower_text = text.lower()
        if not any(k in lower_text for k in ["sdet", "qa", "quality", "test", "automation"]):
            continue

        post_entry = {
            "id": post_id,
            "post_url": post.get("url", ""),
            "author": post.get("author", "Hiring Recruiter"),
            "title": title,
            "snippet": text[:280] + ("..." if len(text) > 280 else ""),
            "emails": emails,
            "job_links": job_links,
            "found_date": datetime.now().strftime("%d-%m-%Y"),
        }

        processed_posts.append(post_entry)
        seen_ids.add(post_id)

        if len(processed_posts) >= max_posts:
            break

    # Update state
    save_seen_posts(seen_ids)
    return processed_posts


if __name__ == "__main__":
    results = find_linkedin_post_opportunities(max_posts=5)
    print(f"Found {len(results)} recruiter post opportunities:")
    print(json.dumps(results, indent=2))
