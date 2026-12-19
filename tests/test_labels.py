import pytest


@pytest.mark.parametrize(
    ("labels", "expected"),
    [
        (("  BUG ",), "bug"),
        (("feature", "Enhancement"), "feature"),
        (("enhancement",), "feature"),
        (("Question", "needs-triage"), "question"),
        (("help",), "question"),
        (("documentation",), "documentation"),
        (("DOCS",), "documentation"),
        (("bug", "enhancement"), None),
        (("needs-triage", "bug report"), None),
        ((), None),
    ],
)
def test_map_target_category(labels: tuple[str, ...], expected: str | None) -> None:
    from issuepilot.labels import map_target_category

    assert map_target_category(labels) == expected
