"""Orchestrate read-only issue triage and local human review."""

import json
import sqlite3
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from pickle import UnpicklingError
from typing import Protocol

from issuepilot.classifier import Prediction
from issuepilot.domain import GitHubIssue
from issuepilot.duplicates import DuplicateCandidate, Embedder, find_duplicates
from issuepilot.github_client import (
    GitHubAPIError,
    GitHubRateLimitError,
    GitHubTimeoutError,
    InvalidRepositoryError,
    MalformedGitHubResponseError,
    NonPublicRepositoryError,
    RepositoryNotFoundError,
    validate_repository,
)
from issuepilot.replies import draft_reply
from issuepilot.storage import ReviewRecord, list_reviews, review_metrics, save_review

V2_MODEL_PATH = Path("models/v2/category_pipeline.joblib")
V2_REPORT_PATH = Path("reports/v2/category_evaluation.json")
REVIEW_DB_PATH = Path("data/reviews.sqlite3")
TRAIN_V2_COMMAND = "python -m scripts.evaluate_dataset_v2"

_IMPORT_ERRORS = {
    GitHubRateLimitError: "GitHub's rate limit was reached. Wait before trying again.",
    GitHubTimeoutError: "The GitHub request timed out. Try again.",
    NonPublicRepositoryError: "Choose a public GitHub repository.",
    RepositoryNotFoundError: "The GitHub repository was not found or is inaccessible.",
    MalformedGitHubResponseError: "GitHub returned an unexpected response. Try again.",
}


class ServiceError(RuntimeError):
    """An expected failure with a message suitable for the local UI."""


class ModelUnavailableError(ServiceError):
    """The local v2 classifier artifact could not be found."""


class IssueFetcher(Protocol):
    def __call__(
        self, repository: str, token: str | None, *, max_pages: int
    ) -> list[GitHubIssue]: ...


class ReviewDatabase(Protocol):
    def save(self, record: ReviewRecord) -> int: ...

    def list(self) -> list[ReviewRecord]: ...


@dataclass(frozen=True)
class SQLiteReviews:
    path: Path

    def save(self, record: ReviewRecord) -> int:
        return save_review(self.path, record)

    def list(self) -> list[ReviewRecord]:
        return list_reviews(self.path)


@dataclass(frozen=True)
class IssueImport:
    repository: str
    issues: tuple[GitHubIssue, ...]


@dataclass(frozen=True)
class ReviewPayload:
    issue: GitHubIssue
    prediction: Prediction
    candidates: tuple[DuplicateCandidate, ...]
    draft: str


@dataclass(frozen=True)
class ReviewReceipt:
    review_id: int


@dataclass(frozen=True)
class ReviewAnalytics:
    metrics: dict[str, int | float]


@dataclass(frozen=True)
class EvaluationScores:
    accuracy: float
    macro_f1: float


@dataclass(frozen=True)
class ModelMetrics:
    random_holdout: EvaluationScores
    cross_repository: EvaluationScores


class IssuePilotService:
    def __init__(
        self,
        fetcher: IssueFetcher,
        classifier: Callable[[GitHubIssue], Prediction],
        embedder: Embedder,
        database: ReviewDatabase,
    ) -> None:
        self._fetcher = fetcher
        self._classify = classifier
        self._embedder = embedder
        self._database = database

    def import_issues(
        self, repository: str, *, max_pages: int, token: str | None = None
    ) -> IssueImport:
        try:
            repository = validate_repository(repository.strip())
        except InvalidRepositoryError:
            raise ServiceError(
                "Enter a GitHub repository in owner/repository format."
            ) from None
        if type(max_pages) is not int or not 1 <= max_pages <= 5:
            raise ServiceError("Choose a page limit between 1 and 5.")
        try:
            return IssueImport(
                repository, tuple(self._fetcher(repository, token, max_pages=max_pages))
            )
        except GitHubAPIError as error:
            message = _IMPORT_ERRORS.get(
                type(error),
                "GitHub could not import issues. Check access and try again.",
            )
        raise ServiceError(message) from None

    def prepare_review(
        self, issue: GitHubIssue, corpus: Sequence[GitHubIssue]
    ) -> ReviewPayload:
        try:
            prediction = self._classify(issue)
            draft = draft_reply(prediction.category, issue)
        except FileNotFoundError:
            raise ModelUnavailableError(
                f"The v2 category model is missing. Run `{TRAIN_V2_COMMAND}` after building the v2 dataset."
            ) from None
        except (
            OSError,
            EOFError,
            TypeError,
            ValueError,
            AttributeError,
            ImportError,
            RuntimeError,
            UnpicklingError,
        ):
            raise ServiceError(
                "The selected issue could not be classified. Check the local v2 model and issue text."
            ) from None
        try:
            candidates = find_duplicates(issue, list(corpus), self._embedder)
        except (OSError, ValueError, ImportError, RuntimeError):
            raise ServiceError(
                "Duplicate candidates are unavailable. Check that the local MiniLM model can load and try again."
            ) from None
        return ReviewPayload(
            issue,
            prediction,
            tuple(candidates),
            draft,
        )

    def save_review(
        self, review: ReviewPayload, decision: str, reply: str, note: str | None
    ) -> ReviewReceipt:
        record = ReviewRecord(
            review.issue.repository,
            review.issue.number,
            review.prediction.category,
            review.prediction.confidence,
            decision,
            reply,
            note,
            datetime.now(UTC),
        )
        try:
            return ReviewReceipt(self._database.save(record))
        except ValueError as error:
            raise ServiceError(str(error)) from None
        except (sqlite3.Error, OSError):
            raise ServiceError(
                "The local review database could not save this decision."
            ) from None

    def analytics(self) -> ReviewAnalytics:
        try:
            return ReviewAnalytics(review_metrics(self._database.list()))
        except (sqlite3.Error, OSError, ValueError):
            raise ServiceError("The local review history could not be read.") from None


def _read_scores(section: dict[str, float]) -> EvaluationScores:
    accuracy, macro_f1 = section["accuracy"], section["macro_f1"]
    if not all(
        type(score) in (float, int) and 0 <= score <= 1
        for score in (accuracy, macro_f1)
    ):
        raise ValueError("Invalid evaluation score.")
    return EvaluationScores(float(accuracy), float(macro_f1))


def read_model_metrics(path: Path) -> ModelMetrics | None:
    """Read and validate the sections shown in the UI from a generated v2 report."""
    try:
        report = json.loads(path.read_text(encoding="utf-8"))
        if report["dataset_version"] != "v2":
            return None
        return ModelMetrics(
            _read_scores(report["random_split"]["raw_text"]),
            _read_scores(report["leave_one_repository_out"]["aggregate"]),
        )
    except (OSError, ValueError, KeyError, TypeError):
        return None
