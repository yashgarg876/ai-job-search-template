import unittest
from tools.daily_digest import (
    check_experience_fit,
    normalize_experience_text,
    assess_fit,
    is_posting_too_old,
    check_visa_sponsorship,
    check_relocation_support,
    is_international_role,
)


class TestDailyDigestExperienceFit(unittest.TestCase):
    def test_normalize_experience_text_numbers_and_words(self):
        self.assertEqual(normalize_experience_text("6 (six) years"), "6 years")
        self.assertEqual(normalize_experience_text("six (6) years"), "6 years")
        self.assertEqual(normalize_experience_text("six years of experience"), "6 years of experience")
        self.assertEqual(normalize_experience_text("five to eight years"), "5 to 8 years")
        self.assertEqual(normalize_experience_text("ten plus years"), "10 plus years")

    def test_reject_words_experience(self):
        cases = [
            ("SDET", "Requires six years of experience in Java"),
            ("SDET", "Looking for six+ years of experience"),
            ("SDET", "Candidate must have 6 (six) years of experience"),
            ("SDET", "Candidate must have six (6) years of experience"),
            ("SDET", "Minimum six years of testing experience"),
            ("SDET", "Experience: six years"),
            ("SDET", "Experience of seven years"),
            ("SDET", "Over six years of experience"),
            ("SDET", "Six or more years of experience"),
            ("SDET", "seven plus years of experience in automation"),
            ("SDET", "minimum of six years of SDET experience"),
            ("SDET", "eight yrs exp in QA"),
            ("SDET", "ten+ years experience"),
            ("SDET", "six+ yrs"),
            ("SDET", "six plus yrs"),
            ("SDET", "six or more yrs"),
            ("SDET", "requires minimum six years"),
            ("SDET", "six to ten years"),
        ]
        for title, desc in cases:
            with self.subTest(desc=desc):
                ok, reason = check_experience_fit(title, desc, [])
                self.assertFalse(ok, f"Expected {desc!r} to be rejected, got ok=True")
                self.assertTrue(len(reason) > 0)

    def test_accept_junior_and_mid_roles_in_words_and_digits(self):
        cases = [
            ("SDET", "Three years of experience"),
            ("SDET", "3-5 years of experience"),
            ("SDET", "three to five years of experience"),
            ("SDET", "3+ years of experience"),
            ("SDET", "four years of experience"),
            ("SDET", "five years of experience"),
            ("SDET", "At least five years of experience"),
            ("SDET", "five+ yrs"),
            ("SDET", "2 to 4 years"),
            ("SDET", "0-3 years"),
            ("SDET", "1-4 years"),
            ("SDET", "2-5 years"),
            ("SDET", "3-6 years"),
            ("SDET", "4-7 years"),
            ("SDET", "Pine Labs operates across six countries with 3 years exp"),
            ("SDET", "Looking for someone with four years of hands-on QA experience"),
            ("QA Automation Lead", "3-5 years experience leading QA automation"),
            ("SDET 3", "4 years of automation engineering experience"),
            ("QA 3", "3 years of test automation"),
        ]
        for title, desc in cases:
            with self.subTest(desc=desc):
                ok, reason = check_experience_fit(title, desc, [])
                self.assertTrue(ok, f"Expected {desc!r} to be accepted, but was rejected with reason: {reason}")

    def test_assess_fit_rejects_roles_requiring_six_years(self):
        fit = assess_fit(
            title="SDET",
            company="Pine Labs",
            description="Requires six years of experience in Java, Selenium, and Rest Assured",
            tags=["sdet", "java"],
        )
        self.assertEqual(fit, "reject")

    def test_assess_fit_rejects_unrelated_tech_and_executive_roles(self):
        cases = [
            ("Security Engineer", "Stripe", "Work on application security infrastructure"),
            ("Cybersecurity Specialist", "Solafune", "Manage cyber defense"),
            ("IAM Security Engineer", "Cloudflare", "Identity and access management"),
            ("Offensive Security Engineer", "Stripe", "Red team security operations"),
            ("Security Detection & Automation Engineer", "Rakuten", "CSDD department"),
            ("DevOps Engineer", "TechCo", "Manage terraform and aws"),
            ("Site Reliability Engineer", "ScaleAI", "Uptime monitoring"),
            ("Assistant Vice President Automation Engineer with Java and Selenium", "Citi", "AVP role"),
            ("Senior Staff Software Engineer, Stripe Dashboard", "Stripe", "Staff leadership"),
            ("Director of Quality", "Enterprise", "Executive director"),
            ("Embedded Software Developer", "AutoCo", "Firmware in C"),
            ("Frontend Developer", "WebCo", "React CSS components"),
            ("Full Stack Developer", "Bank", "React, Node, testing"),
            ("Global Banking & Markets, Futures Technology Full Stack Developer, Analyst/ Associate, Hong Kong", "Goldman Sachs", "Trading apps with automated testing"),
            ("Java Developer", "FinTech", "Core Java and Spring Boot"),
            ("Software Developer", "TechCorp", "Python application development"),
            ("Intern/ Graduate Software Engineer, NZ", "Partly", "Student developer internship"),
            ("Software Engineering Intern", "Google", "Summer internship for students"),
            ("Graduate QA Trainee", "TechCorp", "Fresh graduate campus hire"),
        ]
        for title, company, desc in cases:
            with self.subTest(title=title):
                fit = assess_fit(title, company, desc, [])
                self.assertEqual(fit, "reject", f"Expected {title} to be classified as reject, got {fit}")

    def test_assess_fit_accepts_sdet_and_qa_roles(self):
        cases = [
            ("SDET", "Pine Labs", "Java, Selenium, Appium, Rest Assured", ["sdet"], "high"),
            ("QA Automation Engineer", "Adyen", "Java, Selenium, Payments", ["qa"], "high"),
            ("SDET", "Shopify", "Java, Selenium, TypeScript, Playwright", ["sdet"], "high"),
            ("Senior QA Engineer", "Bolt", "Mobile testing on Android and iOS, REST API testing, agile release testing", ["qa"], "high"),
            ("Manual QA Tester", "Startup", "Manual testing, bug tracking", ["qa"], "high"),
            ("Software Engineer in Test", "Google", "Python, automation, API", ["test"], "medium"),
            ("QA Analyst", "Bank", "Financial testing with Python", ["qa"], "medium"),
            ("Software QA Engineer (Automation)", "SoftwareSeni", "TypeScript, Playwright, Appium", ["qa"], "medium"),
            ("QA Automation Engineer", "CypressCorp", "Cypress, JavaScript testing", ["qa"], "medium"),
            ("Backend Software Engineer", "TechCo", "Java, Spring Boot, MySQL", ["backend"], "low"),
        ]
        for title, company, desc, tags, expected in cases:
            with self.subTest(title=title):
                fit = assess_fit(title, company, desc, tags)
                self.assertEqual(fit, expected, f"Expected {title} to be {expected}, got {fit}")

    def test_is_posting_too_old(self):
        self.assertFalse(is_posting_too_old(None, max_days=1))
        self.assertFalse(is_posting_too_old("", max_days=1))
        self.assertTrue(is_posting_too_old("2026-10-07", max_days=1))
        self.assertTrue(is_posting_too_old("2026-10-15T00:00:00Z", max_days=1))
        self.assertTrue(is_posting_too_old("3 days ago", max_days=1))
        self.assertTrue(is_posting_too_old("2 weeks ago", max_days=1))
        self.assertFalse(is_posting_too_old("1 day ago", max_days=1))
        self.assertFalse(is_posting_too_old("30 days ago", max_days=0))
        self.assertFalse(is_posting_too_old("2026-10-07", max_days=0))


class TestDailyDigestVisaSponsorship(unittest.TestCase):
    def test_positive_visa_sponsorship_phrases(self):
        cases = [
            ("SDET", "We offer full visa sponsorship and relocation support for Tokyo.", [], ""),
            ("QA Engineer", "Visa sponsorship is available for overseas candidates.", [], ""),
            ("Software Engineer in Test", "Apply from abroad welcome. Full visa assistance provided.", [], ""),
            ("SDET", "We sponsor employment pass in Singapore for qualified applicants.", [], ""),
            ("Automation QA", "Role in Japan", ["Apply from abroad", "Ruby"], "tokyodev-search"),
            ("SDET", "TokyoDev opening", ["Visa sponsorship"], "japandev-search"),
        ]
        for title, desc, tags, portal in cases:
            with self.subTest(desc=desc):
                status = check_visa_sponsorship(title, desc, tags, portal=portal)
                self.assertEqual(status, "sponsored")

    def test_negative_visa_sponsorship_phrases(self):
        cases = [
            ("SDET", "Must be legally authorized to work in the UK without sponsorship.", []),
            ("QA Engineer", "No visa sponsorship will be provided for this role.", []),
            ("Software Engineer in Test", "Applicants must be Australian Citizens or PR only.", []),
            ("SDET", "We do not sponsor work visas.", []),
            ("Quality Engineer", "Valid work permit required prior to applying.", []),
        ]
        for title, desc, tags in cases:
            with self.subTest(desc=desc):
                status = check_visa_sponsorship(title, desc, tags)
                self.assertEqual(status, "no_sponsorship")

    def test_unspecified_visa_sponsorship(self):
        status = check_visa_sponsorship(
            title="SDET",
            description="Looking for Java, Selenium, and Rest Assured automation engineer.",
            tags=["java", "selenium"],
        )
        self.assertEqual(status, "unspecified")

    def test_is_international_role(self):
        self.assertTrue(is_international_role("Singapore"))
        self.assertTrue(is_international_role("Sydney, Australia"))
        self.assertTrue(is_international_role("Kuala Lumpur, Malaysia"))
        self.assertTrue(is_international_role("Tokyo, Japan"))
        self.assertTrue(is_international_role("London, UK"))
        self.assertFalse(is_international_role("Noida, India"))
        self.assertFalse(is_international_role("Bangalore, Karnataka"))
        self.assertFalse(is_international_role("Remote"))
        self.assertFalse(is_international_role("Remote, India"))

    def test_check_relocation_support(self):
        cases = [
            ("SDET", "Comprehensive relocation package and flights provided.", [], "provided"),
            ("SDET", "Assistance with relocation to Sydney.", [], "provided"),
            ("SDET", "Join us and relocate to Tokyo.", [], "provided"),
            ("SDET", "No relocation assistance is offered for this role.", [], "not_provided"),
            ("SDET", "Java, Selenium, Rest Assured API testing.", ["relocation assistance"], "provided"),
            ("SDET", "Java, Selenium, Rest Assured API testing.", [], "unspecified"),
        ]
        for title, desc, tags, expected in cases:
            with self.subTest(desc=desc):
                res = check_relocation_support(title, desc, tags)
                self.assertEqual(res, expected)

    def test_assess_fit_rejects_low_fit_international_without_relocation(self):
        # Backend dev is normally low fit. When in Sydney without relocation -> rejected.
        fit_unspecified = assess_fit(
            title="Backend Software Engineer",
            company="Unknown Corp",
            description="Java, Spring Boot, MySQL development.",
            tags=["backend"],
            location="Sydney, Australia",
            relocation_status="unspecified",
        )
        self.assertEqual(fit_unspecified, "reject")

        # Explicitly not provided -> rejected.
        fit_no_reloc = assess_fit(
            title="Backend Software Engineer",
            company="Unknown Corp",
            description="Java, Spring Boot, MySQL. No relocation provided.",
            tags=["backend"],
            location="Singapore",
            relocation_status="not_provided",
        )
        self.assertEqual(fit_no_reloc, "reject")

        # When relocation is provided -> stays low fit.
        fit_with_reloc = assess_fit(
            title="Backend Software Engineer",
            company="Unknown Corp",
            description="Java, Spring Boot, MySQL. Relocation package provided.",
            tags=["backend"],
            location="Sydney, Australia",
            relocation_status="provided",
        )
        self.assertEqual(fit_with_reloc, "low")

        # Domestic / Remote low fit roles -> stays low fit.
        fit_india = assess_fit(
            title="Backend Software Engineer",
            company="Unknown Corp",
            description="Java, Spring Boot, MySQL.",
            tags=["backend"],
            location="Noida, India",
        )
        self.assertEqual(fit_india, "low")

        fit_remote = assess_fit(
            title="Backend Software Engineer",
            company="Unknown Corp",
            description="Java, Spring Boot, MySQL.",
            tags=["backend"],
            location="Remote",
        )
        self.assertEqual(fit_remote, "low")

        # High / Medium fit international roles without relocation are NOT rejected by this rule
        fit_sdet_high = assess_fit(
            title="SDET",
            company="Unknown Corp",
            description="Java, Selenium, Rest Assured, Appium automation.",
            tags=["sdet"],
            location="Singapore",
            relocation_status="unspecified",
        )
        self.assertEqual(fit_sdet_high, "high")

        fit_qa_med = assess_fit(
            title="Manual QA Tester",
            company="Unknown Corp",
            description="Manual testing and bug verification with Python scripting.",
            tags=["qa"],
            location="Singapore",
            relocation_status="unspecified",
        )
        self.assertEqual(fit_qa_med, "medium")

        # Language-agnostic QA role (no programming language specified) -> marked High fit
        fit_qa_no_lang = assess_fit(
            title="Senior QA Engineer, Micromobility Rentals",
            company="Bolt",
            description="Mobile testing on Android and iOS, REST API, agile release testing.",
            tags=["qa"],
            location="Tallinn, Estonia",
            relocation_status="provided",
        )
        self.assertEqual(fit_qa_no_lang, "high")

    # def test_assess_fit_downgrades_international_role_without_sponsorship(self):
    #     fit = assess_fit(
    #         title="SDET",
    #         company="TechCorp Australia",
    #         description="Java, Selenium, Rest Assured. Australian citizens only, no visa sponsorship.",
    #         tags=["sdet", "java"],
    #         location="Sydney, Australia",
    #     )
    #     self.assertEqual(fit, "low")
    #
    #     fit_sponsored = assess_fit(
    #         title="SDET",
    #         company="FinTech Singapore",
    #         description="Java, Selenium, Rest Assured, payment gateway testing. Full visa sponsorship available.",
    #         tags=["sdet", "java"],
    #         location="Singapore",
    #     )
    #     self.assertEqual(fit_sponsored, "high")


class TestCompanyVisaLookup(unittest.TestCase):
    def test_lookup_known_companies(self):
        from tools.company_visa_lookup import lookup_company_visa_policy
        canva_res = lookup_company_visa_policy("Canva Pty Ltd", "Sydney, Australia")
        self.assertEqual(canva_res["visa_sponsorship"], "provided")
        self.assertEqual(canva_res["relocation_support"], "provided")

        grab_res = lookup_company_visa_policy("Grab Singapore", "Singapore")
        self.assertEqual(grab_res["visa_sponsorship"], "provided")
        self.assertEqual(grab_res["relocation_support"], "provided")

    def test_table_row_renders_relocation_visa_column(self):
        from tools.daily_digest import _render_job_table_rows
        jobs = [
            {
                "title": "SDET",
                "company": "Canva",
                "location": "Sydney, Australia",
                "url": "https://example.com/job1",
                "fit": "high",
                "visa_status": "sponsored",
                "visa_notes": "Subclass 482 visa support",
                "recruiter_url": "https://linkedin.com/recruiter",
                "peer_url": "https://linkedin.com/peer",
            },
            {
                "title": "SDET",
                "company": "Pine Labs",
                "location": "Noida, India",
                "url": "https://example.com/job2",
                "fit": "high",
                "visa_status": "unspecified",
                "recruiter_url": "https://linkedin.com/recruiter",
                "peer_url": "https://linkedin.com/peer",
            },
        ]
        html = _render_job_table_rows(jobs)
        self.assertIn("✓ Provided", html)
        self.assertIn("Subclass 482 visa support", html)
        self.assertIn("N/A (Domestic / Remote)", html)


class TestDailyDigestLLMEnrichment(unittest.TestCase):
    def test_enrich_jobs_graceful_fallback_without_api_key(self):
        from unittest.mock import patch
        from tools.daily_digest import enrich_jobs_with_llm

        jobs = [{"title": "SDET", "company": "Stripe", "fit": "medium"}]
        with patch.dict("os.environ", {}, clear=True):
            enriched, summary = enrich_jobs_with_llm(jobs)
            self.assertEqual(enriched[0]["fit"], "medium")
            self.assertEqual(summary, "")

    def test_enrich_jobs_with_mocked_gemini(self):
        import sys
        import json
        from unittest.mock import patch, MagicMock
        from tools import daily_digest

        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.text = json.dumps({
            "executive_summary": "Strong FinTech SDET market today with high overlap for Pine Labs experience.",
            "evaluations": [
                {
                    "id": 0,
                    "fit": "high",
                    "match_reason": "Direct overlap with payment gateway testing and Java Rest Assured automation."
                }
            ]
        })
        mock_client.models.generate_content.return_value = mock_response

        mock_genai = MagicMock()
        mock_genai.Client.return_value = mock_client
        mock_google = MagicMock()
        mock_google.genai = mock_genai

        jobs = [
            {
                "title": "Software Development Engineer in Test",
                "company": "Adyen",
                "location": "Singapore",
                "fit": "medium",
                "description": "Payment platform test automation with Java.",
            }
        ]

        with patch.dict(sys.modules, {"google": mock_google, "google.genai": mock_genai}):
            with patch.dict("os.environ", {"GEMINI_API_KEY": "fake-key"}):
                with patch.object(daily_digest, "HAS_GENAI", True):
                    enriched, summary = daily_digest.enrich_jobs_with_llm(jobs)
                    self.assertEqual(enriched[0]["fit"], "high")
                    self.assertIn("payment gateway", enriched[0]["match_reason"])
                    self.assertIn("Strong FinTech SDET", summary)

    def test_enrich_jobs_fallback_on_api_error(self):
        import sys
        from unittest.mock import patch, MagicMock
        from tools import daily_digest

        mock_client = MagicMock()
        mock_client.models.generate_content.side_effect = RuntimeError("API quota exceeded")
        mock_genai = MagicMock()
        mock_genai.Client.return_value = mock_client
        mock_google = MagicMock()
        mock_google.genai = mock_genai

        jobs = [{"title": "QA Lead", "company": "Acme", "fit": "medium"}]

        with patch.dict(sys.modules, {"google": mock_google, "google.genai": mock_genai}):
            with patch.dict("os.environ", {"GEMINI_API_KEY": "fake-key"}):
                with patch.object(daily_digest, "HAS_GENAI", True), patch("time.sleep"):
                    enriched, summary = daily_digest.enrich_jobs_with_llm(jobs)
                    self.assertEqual(enriched[0]["fit"], "medium")
                    self.assertEqual(summary, "")
                    self.assertEqual(mock_client.models.generate_content.call_count, 5)

    def test_enrich_jobs_timer_cutoff_preserves_executed(self):
        import sys
        import json
        from unittest.mock import patch, MagicMock
        from tools import daily_digest

        mock_client = MagicMock()
        mock_genai = MagicMock()
        mock_genai.Client.return_value = mock_client
        mock_google = MagicMock()
        mock_google.genai = mock_genai

        # Create 30 jobs (2 batches of 25)
        jobs = [{"title": f"SDET {i}", "company": "Pine Labs", "fit": "medium"} for i in range(30)]

        current_sim_time = [100.0]
        def fake_time():
            return current_sim_time[0]

        mock_resp = MagicMock()
        mock_resp.text = json.dumps({
            "executive_summary": "Top fintech roles.",
            "evaluations": [{"id": 0, "fit": "high", "match_reason": "Direct match"}]
        })
        def on_generate(*args, **kwargs):
            # Advance time beyond 600s after batch 1 completes
            current_sim_time[0] = 800.0
            return mock_resp

        mock_client.models.generate_content.side_effect = on_generate

        with patch.dict(sys.modules, {"google": mock_google, "google.genai": mock_genai}):
            with patch.dict("os.environ", {"GEMINI_API_KEY": "fake-key", "GEMINI_MAX_TIMEOUT_SECONDS": "600", "GEMINI_MAX_WORKERS": "1"}):
                with patch.object(daily_digest, "HAS_GENAI", True), patch("tools.daily_digest.time.time", side_effect=fake_time):
                    enriched, summary = daily_digest.enrich_jobs_with_llm(jobs)
                    self.assertEqual(enriched[0]["fit"], "high")
                    # Untouched second batch preserves heuristic fit
                    self.assertEqual(enriched[28]["fit"], "medium")
                    self.assertIn("10m timer cutoff", summary)

    def test_build_email_html_with_ai_executive_summary(self):
        from tools.daily_digest import build_email_html
        jobs = [
            {
                "title": "SDET",
                "company": "Stripe",
                "location": "Remote",
                "url": "https://stripe.com/job",
                "fit": "high",
                "match_reason": "High alignment with card payments.",
                "visa_status": "unspecified",
                "recruiter_url": "https://linkedin.com",
                "peer_url": "https://linkedin.com",
            }
        ]
        html = build_email_html(jobs, "17-10-2026", executive_summary="High quality roles available today.")
        self.assertIn("Jobs Found 1 - 1 high match, 0 medium match", html)
        self.assertIn("<title>Job Digest: 1 opportunity • 17-10-2026</title>", html)
        self.assertIn("AI Alignment & Career Advisory • Gemini", html)
        self.assertIn("High quality roles available today.", html)
        self.assertIn("💡 High alignment with card payments.", html)

    def test_load_candidate_profile_from_real_workspace(self):
        from tools.daily_digest import load_candidate_profile, ROOT
        profile = load_candidate_profile(ROOT)
        self.assertIn("Candidate Profile", profile)

    def test_load_candidate_profile_fallback_and_gemini_md(self):
        import tempfile
        from pathlib import Path
        from tools.daily_digest import load_candidate_profile

        with tempfile.TemporaryDirectory() as tmpdir:
            tmppath = Path(tmpdir)
            # Empty dir -> empty string
            self.assertEqual(load_candidate_profile(tmppath), "")

            # Only GEMINI.md
            gemini_md = tmppath / "GEMINI.md"
            gemini_md.write_text("# Candidate Profile\n- Name: Test User", encoding="utf-8")
            self.assertEqual(load_candidate_profile(tmppath), "# Candidate Profile\n- Name: Test User")

    def test_get_candidate_identity(self):
        from tools.daily_digest import get_candidate_identity, ROOT
        name, email = get_candidate_identity(ROOT)
        self.assertTrue(bool(name))
        self.assertIsInstance(email, str)

    def test_email_jobs_filter_excludes_only_explicit_no_sponsorship_roles(self):
        from tools.daily_digest import is_international_role
        processed_jobs = [
            {"title": "SDET", "company": "Kainos", "location": "London, UK", "fit": "medium", "visa_status": "unspecified"},
            {"title": "SDET", "company": "WRK Digital", "location": "Leeds, UK", "fit": "high", "visa_status": "no_sponsorship"},
            {"title": "SDET", "company": "Canva", "location": "Sydney, Australia", "fit": "high", "visa_status": "sponsored"},
            {"title": "SDET", "company": "Pine Labs", "location": "Noida, India", "fit": "high", "visa_status": "unspecified"},
        ]
        email_jobs = []
        for j in processed_jobs:
            if j.get("fit") == "reject":
                continue
            loc = j.get("location") or ""
            if is_international_role(loc) and j.get("visa_status") == "no_sponsorship":
                continue
            email_jobs.append(j)

        companies = [j["company"] for j in email_jobs]
        self.assertIn("Kainos", companies)
        self.assertNotIn("WRK Digital", companies)
        self.assertIn("Canva", companies)
        self.assertIn("Pine Labs", companies)


    def test_prune_old_seen_jobs(self):
        from datetime import datetime, timedelta
        from tools.daily_digest import prune_old_seen_jobs

        now = datetime.now()
        fresh_date = (now - timedelta(days=2)).strftime("%Y-%m-%d")
        old_date = (now - timedelta(days=10)).strftime("%Y-%m-%d")

        entries = {
            "fresh_job": {"title": "SDET", "company": "Canva", "first_seen": fresh_date},
            "old_job": {"title": "QA", "company": "LegacyCo", "first_seen": old_date},
            "undated_job": {"title": "Lead", "company": "Startup"},
        }

        pruned, removed = prune_old_seen_jobs(entries, max_age_days=7)
        self.assertEqual(removed, 1)
        self.assertIn("fresh_job", pruned)
        self.assertNotIn("old_job", pruned)
        self.assertIn("undated_job", pruned)


class TestDailyDigestJapaneseLanguageAndExp(unittest.TestCase):
    def test_check_japanese_language_fit_rejects_above_basic(self):
        from tools.daily_digest import check_japanese_language_fit
        reject_cases = [
            ("Rakuten", "・ビジネスレベルの英語力および日本語力。\nLanguages\nEnglish (総合 - 3 - 上級), Japanese (総合 - 3 - 上級)"),
            ("SDET", "Requires business-level Japanese and English"),
            ("QA Engineer", "Fluent in Japanese is mandatory"),
            ("Test Automation", "JLPT N2 required"),
            ("SDET", "Japanese: Business"),
            ("SDET", "Japanese (Native or bilingual proficiency)"),
            ("QA", "日本語能力試験N1取得者"),
            ("SDET", "日本語での業務経験およびテスト設計"),
            ("SDET", "Japanese proficiency: Intermediate"),
            ("SDET", "Japanese (総合 - 2 - 中級)"),
            ("SDET", "日本語力：ビジネスレベル"),
            ("SDET", "日本語能力: 上級"),
            ("ITエンジニア (Japanese proficiency)", "We are looking for IT Japanese speaker (JLPT #N2 fluent or higher)... Our Requirements: strong conversational Japanese (business level)."),
            ("【神戸】国内高速道路向けITS製品(料金収受機械)のソフトウェア設計／機械システムセグメント", "国内高速道路向けのITS事業において、高速道路のETCシステム等のソフトウェア開発を担当していただきます。"),
        ]
        for title, desc in reject_cases:
            with self.subTest(desc=desc[:30]):
                ok, reason = check_japanese_language_fit(title, desc, [])
                self.assertFalse(ok, f"Expected reject for {desc!r}, got ok=True")
                self.assertTrue(len(reason) > 0)

    def test_check_japanese_language_fit_accepts_basic_or_none(self):
        from tools.daily_digest import check_japanese_language_fit
        accept_cases = [
            ("SDET", "English is our official company language. No Japanese required."),
            ("SDET", "Basic Japanese is a plus, not required."),
            ("SDET", "Japanese: None"),
            ("SDET", "Conversational Japanese is welcome but not required"),
            ("SDET", "Japanese (総合 - 1 - 初級)"),
            ("SDET", "We use Java and Selenium for test automation in Tokyo."),
            ("SDET", "No Japanese language required for daily engineering."),
        ]
        for title, desc in accept_cases:
            with self.subTest(desc=desc[:30]):
                ok, reason = check_japanese_language_fit(title, desc, [])
                self.assertTrue(ok, f"Expected accept for {desc!r}, got ok=False ({reason})")

    def test_check_experience_fit_rejects_japanese_kanji_and_digits_above_5(self):
        from tools.daily_digest import check_experience_fit
        reject_cases = [
            ("QA自動化エンジニア", "ソフトウェア品質保証（QA）分野において、テスト自動化に重点を置いた7年以上の経験。"),
            ("SDET", "テスト自動化における6年以上の実務経験"),
            ("SDET", "実務経験7年以上必須"),
            ("SDET", "6〜8年のテスト設計経験"),
            ("SDET", "七年以上の実務経験"),
            ("SDET", "Requires over 5 years of experience in Java"),
            ("SDET", "More than 5 years of experience required"),
        ]
        for title, desc in reject_cases:
            with self.subTest(desc=desc[:30]):
                ok, reason = check_experience_fit(title, desc, [])
                self.assertFalse(ok, f"Expected reject for {desc!r}, got ok=True")
                self.assertTrue(len(reason) > 0)

    def test_check_experience_fit_accepts_japanese_exp_within_5(self):
        from tools.daily_digest import check_experience_fit
        accept_cases = [
            ("QA自動化エンジニア", "テスト自動化における3〜5年の実務経験"),
            ("SDET", "2-4年の実務経験"),
            ("SDET", "実務経験3年以上"),
        ]
        for title, desc in accept_cases:
            with self.subTest(desc=desc[:30]):
                ok, reason = check_experience_fit(title, desc, [])
                self.assertTrue(ok, f"Expected accept for {desc!r}, got ok=False ({reason})")

    def test_assess_fit_rejects_rakuten_bspmd_role(self):
        from tools.daily_digest import assess_fit
        title = "BSSプロダクトマネジメント部： QA自動化エンジニア（BSPMD）"
        company = "Rakuten"
        desc = """
業務内容
B2C QAチームの自動テストエンジニアとして、以下の業務を担当していただきます：
・Web、アプリ、API全般における自動テストソリューションの設計と実装。
必須要件：
・ソフトウェア品質保証（QA）分野において、テスト自動化に重点を置いた7年以上の経験。
・ビジネスレベルの英語力および日本語力。
Languages
English (総合 - 3 - 上級), Japanese (総合 - 3 - 上級)
"""
        fit = assess_fit(title, company, desc, [], location="Tokyo, Japan", portal="linkedin-search")
        self.assertEqual(fit, "reject")

    def test_ashby_search_configured_in_portal_groups(self):
        from tools.daily_digest import PORTAL_GROUPS, format_board_badge
        portal_keys = [k for k, _, _, _, _ in PORTAL_GROUPS]
        self.assertIn("ashby-search", portal_keys)
        badge = format_board_badge("ashby-search")
        self.assertIn("Ashby Job Boards", badge)

    def test_company_visa_lookup_for_new_eu_and_ashby_employers(self):
        from tools.company_visa_lookup import lookup_company_visa_policy
        for comp in ["fxpro", "airapps", "justplay", "n26", "klarna", "deliveryhero"]:
            with self.subTest(company=comp):
                policy = lookup_company_visa_policy(comp, "Europe")
                self.assertEqual(policy.get("visa_sponsorship"), "provided")
                self.assertEqual(policy.get("relocation_support"), "provided")


if __name__ == "__main__":
    unittest.main()


