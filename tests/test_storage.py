import sqlite3
from contextlib import closing
from dataclasses import replace
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from issuepilot.storage import ReviewRecord

_NOW = datetime(2026, 12, 20, 12, 0, tzinfo=UTC)


@pytest.fixture
def review() -> "ReviewRecord":
    from issuepilot.storage import ReviewRecord

    return ReviewRecord(
        repository="org/repo",
        issue_number=12,
        predicted_category="bug",
        confidence=0.75,
        decision="approve",
        final_reply="Please share reproduction steps.",
        note="Reproduction details needed.",
        created_at=_NOW,
    )


def test_initialise_creates_missing_parents_and_can_be_repeated(
    tmp_path: Path, review: "ReviewRecord"
) -> None:
    from issuepilot.storage import initialise_database, list_reviews, save_review

    path = tmp_path / "local" / "nested" / "reviews.sqlite3"

    initialise_database(path)
    assert path.is_file()
    assert list_reviews(path) == []

    save_review(path, review)
    initialise_database(path)
    assert list_reviews(path) == [review]


def test_list_reviews_on_an_empty_sqlite_file(tmp_path: Path) -> None:
    from issuepilot.storage import list_reviews

    path = tmp_path / "empty.db"
    with closing(sqlite3.connect(path)):
        pass

    assert list_reviews(path) == []
    assert list_reviews(tmp_path / "missing.db") == []


def test_save_round_trips_fields_and_stores_an_iso_utc_timestamp(
    tmp_path: Path, review: "ReviewRecord"
) -> None:
    from issuepilot.storage import list_reviews, save_review

    path = tmp_path / "reviews.sqlite"
    zoned = replace(
        review, created_at=_NOW.astimezone(timezone(timedelta(hours=5, minutes=30)))
    )

    row_id = save_review(path, zoned)

    assert type(row_id) is int and row_id > 0
    (stored,) = list_reviews(path)
    assert stored == review
    assert stored.created_at.tzinfo is UTC
    with closing(sqlite3.connect(path)) as connection:
        row = connection.execute(
            "SELECT created_at FROM reviews WHERE id = ?", (row_id,)
        ).fetchone()
    assert row == (_NOW.isoformat(),)


def test_multiple_reviews_of_one_issue_are_listed_by_inserted_id(
    tmp_path: Path, review: "ReviewRecord"
) -> None:
    from issuepilot.storage import list_reviews, save_review

    path = tmp_path / "reviews.db"
    edited = replace(
        review,
        decision="edit",
        final_reply="Edited response",
        note=None,
        created_at=review.created_at - timedelta(days=1),
    )
    rejected = replace(review, decision="reject", final_reply="", note="\n \t")

    ids = [save_review(path, record) for record in (review, edited, rejected)]

    assert ids[0] < ids[1] < ids[2]
    assert list_reviews(path) == [review, edited, replace(rejected, note=None)]


def test_quoted_and_sql_like_text_is_stored_verbatim(
    tmp_path: Path, review: "ReviewRecord"
) -> None:
    from issuepilot.storage import list_reviews, save_review

    path = tmp_path / "reviews.db"
    quoted = replace(
        review,
        final_reply=" O'Reilly's example uses SELECT 'review'; \n",
        note="  Reviewer's note about ? placeholders.  ",
    )

    save_review(path, quoted)
    save_review(path, review)

    assert list_reviews(path) == [quoted, review]


@pytest.mark.parametrize(
    ("decision", "category", "confidence"),
    [
        ("approve", "feature", 0.0),
        ("edit", "documentation", 1.0),
        ("reject", "question", 0.5),
    ],
)
def test_accepts_supported_categories_and_confidence_boundaries(
    tmp_path: Path,
    review: "ReviewRecord",
    decision: str,
    category: str,
    confidence: float,
) -> None:
    from issuepilot.storage import list_reviews, save_review

    record = replace(
        review, decision=decision, predicted_category=category, confidence=confidence
    )
    path = tmp_path / "reviews.db"
    save_review(path, record)

    assert list_reviews(path) == [record]


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        ({"repository": ""}, "repository"),
        ({"repository": " \t"}, "repository"),
        ({"issue_number": 0}, "issue_number"),
        ({"issue_number": -1}, "issue_number"),
        ({"issue_number": 1.5}, "issue_number"),
        ({"issue_number": True}, "issue_number"),
        ({"predicted_category": "Bug"}, "predicted_category"),
        ({"predicted_category": "enhancement"}, "predicted_category"),
        ({"confidence": -0.01}, "confidence"),
        ({"confidence": 1.01}, "confidence"),
        ({"confidence": float("nan")}, "confidence"),
        ({"confidence": float("inf")}, "confidence"),
        ({"confidence": float("-inf")}, "confidence"),
        ({"decision": "Approve"}, "decision"),
        ({"decision": "defer"}, "decision"),
        ({"decision": "approve", "final_reply": ""}, "final_reply"),
        ({"decision": "approve", "final_reply": " \t"}, "final_reply"),
        ({"decision": "edit", "final_reply": ""}, "final_reply"),
        ({"decision": "edit", "final_reply": " \n"}, "final_reply"),
        ({"created_at": _NOW.replace(tzinfo=None)}, "created_at"),
    ],
)
def test_invalid_input_never_appends_a_partial_review(
    tmp_path: Path, review: "ReviewRecord", changes: dict[str, object], field: str
) -> None:
    from issuepilot.storage import list_reviews, save_review

    path = tmp_path / "reviews.db"
    original_id = save_review(path, review)

    with pytest.raises(ValueError, match=field):
        save_review(path, replace(review, **changes))

    assert list_reviews(path) == [review]
    assert save_review(path, review) == original_id + 1


def test_database_failure_rolls_back_an_insert_and_releases_the_connection(
    tmp_path: Path, review: "ReviewRecord"
) -> None:
    from issuepilot.storage import list_reviews, save_review

    path = tmp_path / "reviews.db"
    first_id = save_review(path, review)
    # SQLite's FAIL action leaves statement changes for the transaction to roll back.
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.execute("""
            CREATE TRIGGER reject_test_insert AFTER INSERT ON reviews
            WHEN NEW.note = 'simulate a database failure'
            BEGIN SELECT RAISE(FAIL, 'test insert failed'); END
        """)

    with pytest.raises(sqlite3.IntegrityError, match="test insert failed"):
        save_review(path, replace(review, note="simulate a database failure"))

    assert list_reviews(path) == [review]
    assert save_review(path, review) == first_id + 1


def test_review_metrics_for_no_reviews() -> None:
    from issuepilot.storage import review_metrics

    metrics = review_metrics([])

    assert metrics == {
        "total": 0,
        "approve_count": 0,
        "edit_count": 0,
        "reject_count": 0,
        "accepted_count": 0,
        "acceptance_rate": 0.0,
    }
    assert type(metrics["acceptance_rate"]) is float


def test_review_metrics_count_all_decisions_and_include_edits_as_accepted(
    tmp_path: Path, review: "ReviewRecord"
) -> None:
    from issuepilot.storage import list_reviews, review_metrics, save_review

    path = tmp_path / "reviews.db"
    for decision in ("approve", "edit", "edit", "reject", "reject"):
        save_review(path, replace(review, decision=decision))

    assert review_metrics(list_reviews(path)) == {
        "total": 5,
        "approve_count": 1,
        "edit_count": 2,
        "reject_count": 2,
        "accepted_count": 3,
        "acceptance_rate": 0.6,
    }
