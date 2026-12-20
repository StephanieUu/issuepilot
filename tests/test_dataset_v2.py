from collections import Counter

from issuepilot.domain import GitHubIssue


def item(
    number: int, labels: tuple[str, ...], repository: str = "org/a"
) -> GitHubIssue:
    return GitHubIssue(number, repository, "Title", "Body", labels, "open", "")


def test_balancing_is_stable_and_caps_cells_and_majority_share() -> None:
    from scripts.build_dataset_v2 import balance_issues

    manifest = {
        "org/a": {"bug": {"Bug": 1}, "feature": {"Enhancement": 1}},
        "org/b": {"bug": {"type:bug": 1}},
        "org/c": {"bug": {"defect": 1}},
    }
    issues = [item(number, ("Bug",)) for number in range(1, 62)]
    issues += [item(101, ("Bug",)), item(101, ("Enhancement",)), item(61, ("Bug",))]
    issues += [item(number, ("type:bug",), "org/b") for number in range(1, 61)]
    issues += [item(1, ("defect",), "org/c")]

    rows, conflicts = balance_issues(issues, manifest)
    assert (rows, conflicts) == balance_issues(list(reversed(issues)), manifest)
    assert conflicts == 1
    assert Counter(row["repository"] for row in rows) == {
        "org/a": 50,
        "org/b": 50,
        "org/c": 1,
    }
    assert [row["number"] for row in rows if row["repository"] == "org/a"] == list(
        range(61, 11, -1)
    )

    reduced, _ = balance_issues(
        [issue for issue in issues if issue.repository != "org/b"], manifest
    )
    assert [(row["repository"], row["number"]) for row in reduced] == [
        ("org/a", 61),
        ("org/c", 1),
    ]


def test_distribution_checks_minimum_diversity_share_and_cap() -> None:
    from scripts.build_dataset_v2 import validate_distribution

    valid = dict.fromkeys(
        ("org/a", "org/b"),
        dict.fromkeys(("bug", "documentation", "feature", "question"), 20),
    )
    assert validate_distribution(valid) == []

    errors = validate_distribution(
        {
            "org/a": {"bug": 51, "documentation": 20, "feature": 40, "question": 0},
            "org/b": {"bug": 21, "documentation": 19, "feature": 0, "question": 0},
            "org/c": {"bug": 0, "documentation": 0, "feature": 0, "question": 1},
        }
    )
    assert any("org/a × bug" in error and "50 issues" in error for error in errors)
    assert any("feature" in error and "two repositories" in error for error in errors)
    assert any("documentation" in error and "40" in error for error in errors)
    assert any("org/c" in error and "two categories" in error for error in errors)
    assert any("50%" in error for error in errors)


def test_mask_replaces_only_explicit_phrases_and_keeps_source_text() -> None:
    from scripts.evaluate_dataset_v2 import mask_markers

    text = " BUG REPORT: report bug; feature requester. Documentation.\nUsage question and feature request."
    assert (
        mask_markers(text)
        == " [marker]: report bug; feature requester. [marker].\n[marker] and [marker]."
    )
    assert text.startswith(" BUG REPORT")


def test_v2_holdout_requires_all_four_training_classes() -> None:
    from scripts.audit_category_model import AuditIssue, leave_one_repository_out

    rows = [
        AuditIssue("org/a", "bug", "bug text"),
        AuditIssue("org/b", "feature", "feature text"),
    ]
    report = leave_one_repository_out(
        rows, ["org/a", "org/b", "org/empty"], require_all_classes=True
    )
    assert [fold["status"] for fold in report["folds"]] == [
        "invalid_missing_classes",
        "invalid_missing_classes",
        "no_test_rows",
    ]
    assert report["aggregate"]["test_size"] == 0
