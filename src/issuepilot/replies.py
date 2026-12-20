"""Deterministic reply drafts for human review."""

from issuepilot.domain import GitHubIssue

_TEMPLATES = {
    "bug": (
        "Thanks for reporting this. If you haven't already, please share the steps to reproduce "
        "the behavior, what you expected to happen, and your environment details, including the "
        "app version and operating system."
    ),
    "documentation": (
        "Thanks for flagging this. Could you link to the affected page or section and tell us "
        "what was unclear or what information you were looking for?"
    ),
    "feature": (
        "Thanks for the suggestion. Could you describe your use case and expected outcome, "
        "including what you currently do to get there?"
    ),
    "question": (
        "Thanks for your question. Could you share any missing context about what you're trying "
        "to do, what you've tried, and what happened?"
    ),
}


def draft_reply(category: str, issue: GitHubIssue) -> str:
    """Return a marked local draft for a reviewer to edit or approve."""
    try:
        text = _TEMPLATES[category]
    except KeyError:
        raise ValueError(f"Unknown reply category {category!r}.") from None
    return f"Draft reply for issue #{issue.number}\n\n{text}"
