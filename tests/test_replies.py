import pytest

from issuepilot.domain import GitHubIssue

_ISSUE = GitHubIssue(42, "org/repo", "Example issue", "Example details", (), "open", "")


@pytest.mark.parametrize(
    ("category", "expected_phrases"),
    [
        ("bug", ("steps to reproduce", "environment")),
        ("documentation", ("affected page or section",)),
        ("feature", ("use case", "expected outcome")),
        ("question", ("thanks for your question", "context")),
    ],
)
def test_draft_reply_has_a_marker_and_category_specific_request(
    category: str, expected_phrases: tuple[str, ...]
) -> None:
    from issuepilot.replies import draft_reply

    draft = draft_reply(category, _ISSUE)

    assert draft.startswith("Draft reply for issue #42\n\n")
    assert all(phrase in draft.casefold() for phrase in expected_phrases)
    assert draft_reply(category, _ISSUE) == draft


@pytest.mark.parametrize("category", ["", "duplicate", "Bug"])
def test_draft_reply_rejects_unknown_categories(category: str) -> None:
    from issuepilot.replies import draft_reply

    with pytest.raises(ValueError, match="Unknown reply category"):
        draft_reply(category, _ISSUE)
