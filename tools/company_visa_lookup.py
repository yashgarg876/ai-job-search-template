#!/usr/bin/env python3
"""Company Visa & Relocation Policy Lookup and Cache Manager.

Checks whether an employer provides visa sponsorship and relocation support
for roles outside India (APAC, Europe, Middle East, etc.).

Precedence:
1. company_research/<normalized-company>.json cache (30-day TTL)
2. Curated registry of verified international tech/fintech employers
3. Fallback: Unspecified (flags role for manual company verification)
"""

import argparse
import json
import re
import sys
from datetime import datetime, date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE_DIR = ROOT / "company_research"

# Curated registry of verified visa/relocation policies for major international employers
KNOWN_COMPANY_POLICIES: dict[str, dict] = {
    # APAC & Southeast Asia
    "grab": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "Sponsors Singapore Employment Pass (EP); provides relocation flight + initial accommodation allowance.",
    },
    "canva": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "Approved Australian Subclass 482 sponsor; full relocation packages (flights, temporary housing) for Sydney/Melbourne.",
    },
    "atlassian": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "Sponsors work visas and comprehensive relocation for Sydney and European engineering hubs.",
    },
    "agoda": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "Major sponsor in Bangkok, Thailand; provides full international relocation, flights, and work permit support.",
    },
    "sea": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "Sponsors Singapore Employment Pass (EP) and provides relocation for Shopee & SeaMoney engineering teams.",
    },
    "shopee": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "Sponsors Singapore Employment Pass (EP) and relocation assistance for engineering roles.",
    },
    "bytedance": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "Sponsors international tech hires in Singapore, Sydney, and global hubs with relocation support.",
    },
    "tiktok": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "Sponsors international tech hires in Singapore, Sydney, and global hubs with relocation support.",
    },
    "dbs": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "Sponsors Singapore Employment Pass for specialized engineering and fintech talent.",
    },
    "pinelabs": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "Supports regional deployments and work permits for APAC operations (Malaysia, Singapore, Dubai).",
    },

    # FinTech & Payments
    "stripe": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "Sponsors work authorization and provides relocation for engineering hubs (Singapore, Dublin, London).",
    },
    "adyen": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "Sponsors highly skilled migrant visas and provides relocation for Amsterdam, Singapore, and global hubs.",
    },
    "revolut": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "Sponsors international talent across global tech hubs with visa assistance and relocation support.",
    },
    "wise": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "Offers visa sponsorship and relocation support for engineering roles in London, Tallinn, Singapore.",
    },
    "bolt": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "Sponsors Estonian D-Visa / EU Blue Card and provides relocation packages for Tallinn and European engineering hubs.",
    },
    "fxpro": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "Cyprus-based FinTech broker; provides full visa sponsorship and international relocation package to Limassol.",
    },
    "airapps": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "Mobile app ecosystem; provides confirmed work visa sponsorship and European relocation support.",
    },
    "justplay": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "Berlin-based loyalty/gaming platform; sponsors German work visas / EU Blue Card with relocation assistance.",
    },
    "justplaygmbh": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "Berlin-based loyalty/gaming platform; sponsors German work visas / EU Blue Card with relocation assistance.",
    },
    "n26": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "Berlin-based digital bank; sponsors German work visas / EU Blue Card with relocation assistance.",
    },
    "klarna": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "Stockholm-based FinTech; provides work visa sponsorship and relocation support across European tech hubs.",
    },
    "deliveryhero": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "Berlin-based tech delivery scale-up; sponsors visas and relocation packages to Berlin HQ.",
    },
    "personio": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "Munich-based HR tech SaaS; sponsors work visas and relocation packages for Munich and European hubs.",
    },
    "wolt": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "Helsinki-based tech platform (DoorDash subsidiary); sponsors visas and relocation for engineering roles in Europe.",
    },
    "zalando": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "Berlin-based tech scale-up; sponsors EU Blue Cards and relocation support to Berlin.",
    },
    "traderepublic": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "Berlin-based FinTech neobroker; sponsors German work visas / EU Blue Card and relocation assistance.",
    },
    "traderepublicbank": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "Berlin-based FinTech neobroker; sponsors German work visas / EU Blue Card and relocation assistance.",
    },
    "sumup": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "Global payment platform; sponsors work visas and relocation across European engineering hubs.",
    },
    "monzo": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "UK digital bank; sponsors UK Skilled Worker visas and relocation assistance for engineering roles.",
    },
    "getyourguide": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "Berlin travel tech scale-up; sponsors German work visas / EU Blue Card and relocation packages.",
    },
    "hellofresh": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "Global tech/e-commerce leader in Berlin; sponsors EU Blue Card visas and relocation assistance.",
    },
    "cognite": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "Industrial AI software in Oslo and European hubs; provides visa sponsorship and relocation support.",
    },
    "agilerobotsse": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "Robotics scale-up in Munich; provides German work visa sponsorship and relocation support.",
    },
    "arxroboticsgmbh": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "Autonomous robotics scale-up in Munich; provides EU visa sponsorship and relocation.",
    },
    "navvis": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "Spatial AI tech in Munich; provides visa sponsorship and international relocation assistance.",
    },
    "prolific": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "AI data platform in London; provides UK work visa sponsorship and relocation support.",
    },
    "decathlontechnology": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "Decathlon Digital/Tech; provides work authorization support and relocation assistance in Europe.",
    },
    "pleo": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "FinTech unicorn in Copenhagen and London; provides visa sponsorship and relocation support.",
    },
    "n8n": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "Workflow automation platform in Berlin; provides German visa sponsorship and relocation support.",
    },
    "paypal": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "Sponsors employment visas and provides relocation for international engineering roles.",
    },

    # Japan Tech (English-friendly tech firms)
    "paypay": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "English engineering environment; sponsors Japan Engineer visas and provides relocation bonus to Tokyo.",
    },
    "rakuten": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "Official English working environment; sponsors work visas and offers relocation support to Tokyo.",
    },
    "mercari": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "Comprehensive relocation support and Japan work visa sponsorship for international engineers.",
    },
    "smartnews": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "Sponsors Japan work visas and relocation to Tokyo.",
    },
    "caddi": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "English engineering environment; sponsors Japan Engineer visas and provides relocation support to Tokyo.",
    },
    "line": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "Sponsors Japan work visas and relocation support for Tokyo engineering roles.",
    },
    "lineyahoo": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "Sponsors Japan work visas and relocation support for Tokyo engineering roles.",
    },
    "wovenbytoyota": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "Full visa sponsorship and relocation assistance to Tokyo for software and test engineers.",
    },
    "wovenplanet": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "Full visa sponsorship and relocation assistance to Tokyo for software and test engineers.",
    },
    "moneyforward": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "English engineering teams; sponsors work visas and relocation to Tokyo for international developers.",
    },
    "autify": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "AI test automation platform; remote/Tokyo hybrid, full visa sponsorship and relocation support.",
    },
    "hennge": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "100% English working language; full visa sponsorship and international onboarding to Tokyo.",
    },
    "paidy": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "PayPal subsidiary in Tokyo; sponsors Japan work visas and relocation for payment/fintech engineers.",
    },
    "fastretailing": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "Uniqlo parent company; sponsors work visas and relocation packages to Tokyo global headquarters.",
    },
    "uniqlo": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "Fast Retailing global HQ; sponsors work visas and relocation packages to Tokyo.",
    },
    "sony": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "Sony Group / PlayStation; comprehensive relocation packages and visa sponsorship for Tokyo tech roles.",
    },
    "sonyinteractiveentertainment": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "PlayStation engineering; comprehensive relocation packages and visa sponsorship for Tokyo roles.",
    },
    "ubie": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "HealthTech AI; global English engineering org, sponsors visas and relocation to Tokyo.",
    },
    "mujin": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "Robotics automation; 100% English engineering organization in Tokyo with visa & relocation support.",
    },
    "legalon": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "LegalTech AI; sponsors visas and relocation support for Tokyo engineering teams.",
    },
    "legalontechnologies": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "LegalTech AI; sponsors visas and relocation support for Tokyo engineering teams.",
    },
    "preferrednetworks": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "Top AI/deep learning lab in Tokyo; sponsors international engineering talent with visa support.",
    },
    "pfn": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "Preferred Networks; sponsors international engineering talent with visa support in Tokyo.",
    },
    "sansan": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "B2B SaaS; English engineering division in Tokyo with visa sponsorship and relocation support.",
    },

    # UAE / Dubai
    "careem": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "Provides UAE residency visa sponsorship and relocation assistance for Dubai tech roles.",
    },
    "emiratesnbd": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "Sponsors UAE employment residence visas for specialized digital and IT roles.",
    },

    # Big Tech Global
    "google": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "Comprehensive visa sponsorship and global relocation package for qualified engineers.",
    },
    "microsoft": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "Comprehensive visa sponsorship and global relocation package for qualified engineers.",
    },
    "amazon": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "Comprehensive visa sponsorship and global relocation package for qualified engineers.",
    },
    "meta": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "Comprehensive visa sponsorship and global relocation package for qualified engineers.",
    },
    "datadog": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "Offers visa sponsorship and relocation support across international tech hubs.",
    },
    "salesforce": {
        "visa_sponsorship": "provided",
        "relocation_support": "provided",
        "notes": "Sponsors work visas and relocation for mid/senior software engineers in major hubs.",
    },
}


def normalize_company_slug(name: str) -> str:
    """Normalize company name to canonical lowercase alphanumeric slug."""
    if not name:
        return ""
    c = name.lower().strip()
    c = re.sub(
        r"\b(inc|incorporated|llc|ltd|limited|pvt|pvt\s+ltd|private\s+limited|pty|pty\s+ltd|technologies|technology|corp|corporation|group|gmbh|aps|a/s)\b\.?",
        "",
        c,
    )
    c = re.sub(r"[^a-z0-9]", "", c)
    return c.strip()


def normalize_file_slug(name: str) -> str:
    """Normalize company name for company_research/<name>.json file path."""
    if not name:
        return ""
    c = name.lower().strip()
    c = re.sub(r"[^a-z0-9]+", "-", c)
    return c.strip("-")


def get_cached_policy(company: str) -> dict | None:
    """Read cached company research from company_research/<name>.json if within 30-day TTL."""
    if not company:
        return None
    file_slug = normalize_file_slug(company)
    cache_file = CACHE_DIR / f"{file_slug}.json"
    if not cache_file.is_file():
        # Try alphanumeric slug fallback
        norm_slug = normalize_company_slug(company)
        cache_file = CACHE_DIR / f"{norm_slug}.json"
        if not cache_file.is_file():
            return None

    try:
        data = json.loads(cache_file.read_text(encoding="utf-8"))
        fetched_str = data.get("fetched_date")
        if fetched_str:
            fetched_dt = date.fromisoformat(fetched_str)
            if (date.today() - fetched_dt).days > 30:
                return None  # Stale cache

        # Check if cache contains visa/relocation information
        if "visa_sponsorship" in data:
            return {
                "visa_sponsorship": data.get("visa_sponsorship", "unspecified"),
                "relocation_support": data.get("relocation_support", "unspecified"),
                "notes": data.get("notes") or data.get("visa_notes", ""),
                "source": f"cache:{cache_file.name}",
            }
    except Exception:
        return None
    return None


def lookup_company_visa_policy(company: str, location: str = "") -> dict:
    """Lookup company visa sponsorship and relocation policy.

    Returns dict:
      {
        "visa_sponsorship": "provided" | "not_provided" | "unspecified",
        "relocation_support": "provided" | "not_provided" | "unspecified",
        "notes": str,
        "source": "cache" | "registry" | "unspecified"
      }
    """
    if not company:
        return {
            "visa_sponsorship": "unspecified",
            "relocation_support": "unspecified",
            "notes": "",
            "source": "unspecified",
        }

    # 1. Check local company_research cache
    cached = get_cached_policy(company)
    if cached:
        return cached

    # 2. Check curated registry of verified international tech employers
    norm_slug = normalize_company_slug(company)
    if norm_slug in KNOWN_COMPANY_POLICIES:
        entry = KNOWN_COMPANY_POLICIES[norm_slug]
        return {
            "visa_sponsorship": entry.get("visa_sponsorship", "provided"),
            "relocation_support": entry.get("relocation_support", "provided"),
            "notes": entry.get("notes", ""),
            "source": "registry",
        }

    # Also check if any known key is a substring or word match
    for k, entry in KNOWN_COMPANY_POLICIES.items():
        if k in norm_slug or norm_slug in k:
            return {
                "visa_sponsorship": entry.get("visa_sponsorship", "provided"),
                "relocation_support": entry.get("relocation_support", "provided"),
                "notes": entry.get("notes", ""),
                "source": "registry",
            }

    # 3. Default unspecified
    return {
        "visa_sponsorship": "unspecified",
        "relocation_support": "unspecified",
        "notes": "",
        "source": "unspecified",
    }


def save_company_visa_cache(
    company: str,
    visa_sponsorship: str,
    relocation_support: str,
    notes: str,
    sources: dict | None = None,
) -> Path:
    """Persist verified company visa & relocation findings to company_research/<name>.json."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    file_slug = normalize_file_slug(company)
    cache_file = CACHE_DIR / f"{file_slug}.json"

    today_iso = date.today().isoformat()
    doc = {
        "company": company,
        "fetched_date": today_iso,
        "visa_sponsorship": visa_sponsorship,
        "relocation_support": relocation_support,
        "notes": notes,
        "sources": sources or {"web_search": {"notes": notes}},
    }

    cache_file.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return cache_file


def main():
    parser = argparse.ArgumentParser(description="Lookup company visa sponsorship and relocation policy")
    parser.add_argument("company", help="Company name to look up")
    parser.add_argument("location", nargs="?", default="", help="Optional job location")
    parser.add_argument("--set-visa", choices=["provided", "not_provided", "unspecified"], help="Set and cache visa status")
    parser.add_argument("--set-relocation", choices=["provided", "not_provided", "unspecified"], help="Set and cache relocation status")
    parser.add_argument("--notes", default="", help="Notes describing the verified policy")
    args = parser.parse_args()

    if args.set_visa or args.set_relocation:
        saved_path = save_company_visa_cache(
            company=args.company,
            visa_sponsorship=args.set_visa or "unspecified",
            relocation_support=args.set_relocation or "unspecified",
            notes=args.notes,
        )
        print(f"Saved company visa research to {saved_path}")
        return

    result = lookup_company_visa_policy(args.company, args.location)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
