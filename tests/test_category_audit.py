from hashlib import sha256

import pytest
from sklearn.model_selection import train_test_split


def test_source_matrix_includes_repositories_with_no_rows() -> None:
    from scripts.audit_category_model import AuditIssue, source_matrix

    rows = [
        AuditIssue("org/one", "feature", "text"),
        AuditIssue("org/one", "bug", "more"),
    ]

    assert source_matrix(rows, ["org/one", "org/empty"]) == {
        "org/one": {"bug": 1, "documentation": 0, "feature": 1, "question": 0},
        "org/empty": {"bug": 0, "documentation": 0, "feature": 0, "question": 0},
    }


def test_duplicate_report_counts_crossing_groups_and_held_out_rows() -> None:
    from scripts.audit_category_model import AuditIssue, exact_duplicates

    rows = [
        AuditIssue.from_row(
            {"repository": "org/one", "category": "bug", "title": title, "body": body}
        )
        for title, body in [
            (" Repeated ", " Body  "),
            ("Repeated", "Body"),
            ("Repeated", "Body"),
            ("Also repeated", None),
            (" Also repeated", ""),
            ("repeated", "Body"),
        ]
    ]

    report = exact_duplicates(rows, [0, 3, 4], [1, 2, 5])

    assert report["duplicate_group_count"] == 2
    assert report["duplicate_row_count"] == 5
    assert report["cross_split_group_count"] == 1
    assert report["cross_split_row_count"] == 3
    assert report["cross_split_test_row_count"] == 2
    assert {
        "sha256": sha256(b"Repeated\nBody").hexdigest(),
        "train_indices": [0],
        "test_indices": [1, 2],
    } in report["groups"]


def test_reconstructed_indices_use_original_stratified_row_order() -> None:
    from scripts.audit_category_model import AuditIssue, reconstruct_split

    categories = ["bug", "question", "feature", "documentation"] * 5
    rows = [
        AuditIssue("org/one", category, f"row {index}")
        for index, category in enumerate(categories)
    ]
    counts = dict.fromkeys(categories, 5)
    report = {
        "dataset_row_count": 20,
        "class_counts": counts,
        "train_size": 16,
        "test_size": 4,
        "random_state": 42,
        "test_fraction": 0.2,
        "train_class_counts": dict.fromkeys(categories, 4),
        "test_class_counts": dict.fromkeys(categories, 1),
    }
    texts = [row.text for row in rows]
    train_text, test_text, _, _ = train_test_split(
        texts, categories, test_size=0.2, random_state=42, stratify=categories
    )

    train, test = reconstruct_split(rows, report)

    assert [rows[index].text for index in train] == train_text
    assert [rows[index].text for index in test] == test_text
    with pytest.raises(ValueError, match="saved split"):
        reconstruct_split(rows, {**report, "test_size": 5})


def test_repository_baseline_uses_only_slugs_and_training_labels() -> None:
    from scripts.audit_category_model import AuditIssue, repository_only

    rows = [
        AuditIssue(repo, category, "Same text in every row")
        for repo, category in [
            ("org/a", "bug"),
            ("org/a", "bug"),
            ("org/b", "feature"),
            ("org/a", "question"),
            ("org/b", "feature"),
            ("org/c", "bug"),
        ]
    ]
    report = repository_only(rows, [0, 1, 2], [3, 4, 5])

    assert report["category_by_repository"] == {"org/a": "bug", "org/b": "feature"}
    assert report["unseen_repository_test_rows"] == 1
    assert report["accuracy"] == pytest.approx(2 / 3)
    assert report["macro_f1"] == pytest.approx((2 / 3 + 1) / 4)


def test_repository_folds_include_missing_classes_and_zero_row_sources() -> None:
    from scripts.audit_category_model import AuditIssue, leave_one_repository_out

    rows = [
        AuditIssue(repo, category, text)
        for repo, category, text in [
            ("org/one", "bug", "crash error"),
            ("org/one", "feature", "new feature"),
            ("org/two", "bug", "crash error"),
            ("org/two", "question", "usage question"),
        ]
        for _ in range(2)
    ]
    report = leave_one_repository_out(rows, ["org/one", "org/two", "org/empty"])
    one, two, empty = report["folds"]

    assert one["missing_train_classes"] == ["documentation", "feature"]
    assert one["train_classes"] == ["bug", "question"]
    assert one["test_classes"] == ["bug", "feature"]
    assert one["status"] == two["status"] == "evaluated"
    assert empty["status"] == "no_test_rows"
    assert empty["accuracy"] is None
    assert report["aggregate"]["test_size"] == 8
    assert report["aggregate"]["class_support"] == {
        "bug": 4,
        "documentation": 0,
        "feature": 2,
        "question": 2,
    }


def test_repository_folds_record_failed_fits_and_their_coverage() -> None:
    from scripts.audit_category_model import AuditIssue, leave_one_repository_out

    rows = [
        AuditIssue("org/one", "bug", "alpha"),
        AuditIssue("org/one", "feature", "unique"),
        AuditIssue("org/two", "question", "separate"),
    ]
    report = leave_one_repository_out(rows, ["org/one", "org/two"])

    assert [fold["status"] for fold in report["folds"]] == ["failed", "failed"]
    assert "two training classes" in report["folds"][0]["reason"]
    assert report["folds"][1]["reason"]
    assert report["aggregate"]["test_size"] == 0
    assert report["aggregate"]["accuracy"] is None


def test_marker_report_counts_rows_per_phrase_and_target() -> None:
    from scripts.audit_category_model import AuditIssue, template_markers

    rows = [
        AuditIssue("org/one", "bug", "Bug Report\nBUG REPORT and Documentation"),
        AuditIssue("org/one", "bug", "feature requester\nusage question"),
        AuditIssue("org/one", "feature", "FEATURE REQUEST"),
        AuditIssue("org/one", "feature", "bug\nreport"),
    ]

    counts = template_markers(rows)

    assert counts["bug"] == {
        "bug report": 1,
        "feature request": 0,
        "documentation": 1,
        "usage question": 1,
        "any_marker": 2,
    }
    assert counts["feature"]["any_marker"] == 1
    assert counts["documentation"]["any_marker"] == 0
