"""Persist human review decisions in a local SQLite history."""

import sqlite3
from collections import Counter
from collections.abc import Iterator
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from math import isfinite
from numbers import Real
from pathlib import Path
from typing import cast

from issuepilot.labels import TARGET_CATEGORIES

_DECISIONS = ("approve", "edit", "reject")
_CREATE_REVIEWS = """
    CREATE TABLE IF NOT EXISTS reviews (
        id INTEGER PRIMARY KEY,
        repository TEXT NOT NULL,
        issue_number INTEGER NOT NULL,
        predicted_category TEXT NOT NULL,
        confidence REAL NOT NULL,
        decision TEXT NOT NULL,
        final_reply TEXT NOT NULL,
        note TEXT,
        created_at TEXT NOT NULL
    )
"""


@dataclass(frozen=True)
class ReviewRecord:
    repository: str
    issue_number: int
    predicted_category: str
    confidence: float
    decision: str
    final_reply: str
    note: str | None
    created_at: datetime


def _validate_review(record: ReviewRecord) -> None:
    if not isinstance(record.repository, str) or not record.repository.strip():
        raise ValueError("repository must be non-empty.")
    if type(record.issue_number) is not int or record.issue_number <= 0:
        raise ValueError("issue_number must be a positive integer.")
    if record.predicted_category not in TARGET_CATEGORIES:
        raise ValueError(
            "predicted_category must be bug, documentation, feature, or question."
        )
    if (
        not isinstance(record.confidence, Real)
        or not 0 <= record.confidence <= 1
        or not isfinite(record.confidence)
    ):
        raise ValueError("confidence must be finite and between 0 and 1 inclusive.")
    if record.decision not in _DECISIONS:
        raise ValueError("decision must be approve, edit, or reject.")
    if not isinstance(record.final_reply, str) or (
        record.decision != "reject" and not record.final_reply.strip()
    ):
        raise ValueError(
            "final_reply must be text and cannot be blank for approve or edit."
        )
    if record.note is not None and not isinstance(record.note, str):
        raise ValueError("note must be text or None.")
    if (
        not isinstance(record.created_at, datetime)
        or record.created_at.utcoffset() is None
    ):
        raise ValueError("created_at must be a timezone-aware datetime.")


@contextmanager
def _write_transaction(path: Path) -> Iterator[sqlite3.Connection]:
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path, isolation_level=None)) as connection, connection:
        connection.execute("BEGIN IMMEDIATE")
        connection.execute(_CREATE_REVIEWS)
        yield connection


def initialise_database(path: Path) -> None:
    """Create the review database and schema if needed."""
    with _write_transaction(path):
        pass


def save_review(path: Path, record: ReviewRecord) -> int:
    """Append a validated review and return its inserted row ID."""
    _validate_review(record)
    note = record.note if record.note and record.note.strip() else None
    timestamp = record.created_at.astimezone(UTC).isoformat()
    with _write_transaction(path) as connection:
        cursor = connection.execute(
            """
            INSERT INTO reviews (
                repository, issue_number, predicted_category, confidence,
                decision, final_reply, note, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                record.repository,
                record.issue_number,
                record.predicted_category,
                float(record.confidence),
                record.decision,
                record.final_reply,
                note,
                timestamp,
            ),
        )
        row_id = cast(int, cursor.lastrowid)
    return row_id


def list_reviews(path: Path) -> list[ReviewRecord]:
    """Read stored reviews in insertion order, with UTC timestamps."""
    if not path.exists():
        return []

    with closing(sqlite3.connect(path, isolation_level=None)) as connection, connection:
        connection.execute("BEGIN")
        table = connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type = ? AND name = ?",
            ("table", "reviews"),
        ).fetchone()
        if table is None:
            return []
        rows = connection.execute("""
            SELECT repository, issue_number, predicted_category, confidence,
                   decision, final_reply, note, created_at
            FROM reviews ORDER BY id ASC
        """).fetchall()

    return [
        ReviewRecord(*fields, datetime.fromisoformat(timestamp).astimezone(UTC))
        for *fields, timestamp in rows
    ]


def review_metrics(records: list[ReviewRecord]) -> dict[str, int | float]:
    """Count review decisions and treat approvals and edits as accepted."""
    counts = Counter(record.decision for record in records)
    total = len(records)
    accepted = counts["approve"] + counts["edit"]
    return {
        "total": total,
        "approve_count": counts["approve"],
        "edit_count": counts["edit"],
        "reject_count": counts["reject"],
        "accepted_count": accepted,
        "acceptance_rate": accepted / total if total else 0.0,
    }
