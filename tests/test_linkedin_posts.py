import unittest
from tools.linkedin_posts import filter_clean_job_links, extract_post_entities


class TestLinkedInPosts(unittest.TestCase):
    def test_filter_clean_job_links_excludes_whatsapp_and_telegram(self):
        urls = [
            "https://chat.whatsapp.com/INVITECODE123",
            "https://wa.me/919876543210",
            "https://t.me/sdet_jobs_group",
            "https://telegram.me/joinchat/xyz",
            "https://instagram.com/recruiter_page",
            "https://job-boards.greenhouse.io/figma/jobs/5426468004",
            "https://jobs.lever.co/stripe/12345",
            "https://careers.company.com/apply/sdet",
        ]
        clean = filter_clean_job_links(urls)
        self.assertNotIn("https://chat.whatsapp.com/INVITECODE123", clean)
        self.assertNotIn("https://wa.me/919876543210", clean)
        self.assertNotIn("https://t.me/sdet_jobs_group", clean)
        self.assertNotIn("https://telegram.me/joinchat/xyz", clean)
        self.assertNotIn("https://instagram.com/recruiter_page", clean)

        self.assertIn("https://job-boards.greenhouse.io/figma/jobs/5426468004", clean)
        self.assertIn("https://jobs.lever.co/stripe/12345", clean)
        self.assertIn("https://careers.company.com/apply/sdet", clean)

    def test_extract_post_entities(self):
        sample_post = """
        We are hiring Senior SDET (Java, Selenium, Rest Assured)!
        Experience: 3-5 years.
        Location: Noida / Hybrid.
        Apply directly: https://careers.fintech.com/jobs/sdet-senior
        Or send your CV to careers@fintech.com or recruiter.tech@gmail.com
        Join our telegram channel: https://t.me/fake_jobs
        WhatsApp updates: https://chat.whatsapp.com/fake_group
        """
        emails, links = extract_post_entities(sample_post)

        self.assertIn("careers@fintech.com", emails)
        self.assertIn("recruiter.tech@gmail.com", emails)
        self.assertIn("https://careers.fintech.com/jobs/sdet-senior", links)

        # Confirm strict exclusion of whatsapp and telegram
        for link in links:
            self.assertNotIn("whatsapp", link.lower())
            self.assertNotIn("t.me", link.lower())


if __name__ == "__main__":
    unittest.main()
