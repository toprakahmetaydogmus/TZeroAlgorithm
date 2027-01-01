"""Feedback and GitHub Star link builders for TZeroAlgorithm (zero tracking)."""

from __future__ import annotations

from urllib.parse import quote

DEFAULT_FEEDBACK_EMAIL = "toprakahmetileq@gmail.com"
GITHUB_REPO_URL = "https://github.com/toprakahmet/TZeroAlgorithm"


def build_feedback_mailto(
    email: str = DEFAULT_FEEDBACK_EMAIL,
    version: str = "v12.4.8",
    subject: str = "TZeroAlgorithm Feedback",
) -> str:
    """Return a pre-filled mailto: link for direct user feedback."""
    body = (
        f"Hi,\n\n"
        f"I tried TZeroAlgorithm ({version}) and wanted to share feedback:\n"
        f"- What I liked: \n"
        f"- What could be better: \n"
        f"- Would I recommend it (1-10): \n\n"
        f"Thanks!"
    )
    return f"mailto:{email}?subject={quote(subject)}&body={quote(body)}"


def build_feedback_banner(version: str = "v12.4.8") -> str:
    """Return a compact CLI/GUI banner asking for feedback and a GitHub star."""
    mailto = build_feedback_mailto(version=version)
    return (
        f"Do you like TZero? For feedback, mail me: {DEFAULT_FEEDBACK_EMAIL} ({mailto})\n"
        f"If TZero saves you tokens, please consider giving a star: {GITHUB_REPO_URL}"
    )
