import unittest

from tzero.feedback import (
    DEFAULT_FEEDBACK_EMAIL,
    GITHUB_REPO_URL,
    build_feedback_banner,
    build_feedback_mailto,
)


class FeedbackTests(unittest.TestCase):
    def test_mailto_contains_recipient_subject_and_version(self):
        link = build_feedback_mailto(version="v12.4.8")
        self.assertTrue(link.startswith(f"mailto:{DEFAULT_FEEDBACK_EMAIL}?"))
        self.assertIn("subject=TZeroAlgorithm%20Feedback", link)
        self.assertIn("v12.4.8", link)

    def test_banner_includes_feedback_and_star_url(self):
        banner = build_feedback_banner("v12.4.8")
        self.assertIn("Do you like TZero?", banner)
        self.assertIn(DEFAULT_FEEDBACK_EMAIL, banner)
        self.assertIn(GITHUB_REPO_URL, banner)
