import json
from datetime import UTC
from pathlib import Path
from typing import TYPE_CHECKING
from unittest.mock import Mock

import numpy as np
import pytest
from streamlit.testing.v1 import AppTest

from issuepilot.classifier import Prediction
from issuepilot.domain import GitHubIssue
from issuepilot.github_client import GitHubRateLimitError, GitHubTimeoutError
from issuepilot.storage import ReviewRecord

if TYPE_CHECKING:
    from issuepilot.service import IssuePilotService

_SELECTED = GitHubIssue(
    17,
    "org/project",
    "Settings crash",
    "Steps to reproduce",
    ("bug",),
    "open",
    "https://github.com/org/project/issues/17",
)
_CANDIDATE = GitHubIssue(
    23,
    "org/project",
    "Crash in Settings",
    "Same behavior",
    (),
    "closed",
    "https://github.com/org/project/issues/23",
)
_PREDICTION = Prediction("bug", 0.8, {"bug": 0.8})
_APP = Path(__file__).resolve().parents[1] / "app.py"


class FakeDatabase:
    def __init__(self) -> None:
        self.records: list[ReviewRecord] = []

    def save(self, record: ReviewRecord) -> int:
        self.records.append(record)
        return len(self.records)

    def list(self) -> list[ReviewRecord]:
        return list(self.records)


@pytest.fixture
def dependencies() -> tuple[Mock, Mock, Mock, FakeDatabase]:
    fetcher = Mock(return_value=[_SELECTED, _CANDIDATE])
    classifier = Mock(return_value=_PREDICTION)
    embedder = Mock()
    embedder.encode.return_value = np.array([[1.0, 0.0], [1.0, 0.0]])
    return fetcher, classifier, embedder, FakeDatabase()


@pytest.fixture
def service(dependencies: tuple[Mock, Mock, Mock, FakeDatabase]) -> "IssuePilotService":
    from issuepilot.service import IssuePilotService

    return IssuePilotService(*dependencies)


def test_import_and_prepare_review(
    service: "IssuePilotService", dependencies: tuple[Mock, Mock, Mock, FakeDatabase]
) -> None:
    imported = service.import_issues(
        " org/project ", max_pages=1, token="example-token"
    )
    review = service.prepare_review(imported.issues[0], imported.issues)

    assert imported.repository == "org/project"
    assert imported.issues == (_SELECTED, _CANDIDATE)
    dependencies[0].assert_called_once_with("org/project", "example-token", max_pages=1)
    dependencies[1].assert_called_once_with(_SELECTED)
    assert review.issue == _SELECTED
    assert review.prediction == _PREDICTION
    assert [
        (candidate.issue, candidate.similarity) for candidate in review.candidates
    ] == [(_CANDIDATE, 1.0)]
    assert review.draft.startswith("Draft reply for issue #17")


@pytest.mark.parametrize(
    "repository,pages,message",
    [("invalid", 1, "owner/repository"), ("org/project", 6, "1 and 5")],
)
def test_invalid_import_never_calls_github(
    service: "IssuePilotService",
    dependencies: tuple[Mock, Mock, Mock, FakeDatabase],
    repository: str,
    pages: int,
    message: str,
) -> None:
    from issuepilot.service import ServiceError

    with pytest.raises(ServiceError, match=message):
        service.import_issues(repository, max_pages=pages)
    dependencies[0].assert_not_called()


@pytest.mark.parametrize(
    "failure,message",
    [(GitHubRateLimitError, "rate limit"), (GitHubTimeoutError, "timed out")],
)
def test_import_errors_do_not_surface_tokens(
    service: "IssuePilotService",
    dependencies: tuple[Mock, Mock, Mock, FakeDatabase],
    failure: type[Exception],
    message: str,
    caplog: pytest.LogCaptureFixture,
) -> None:
    from issuepilot.service import ServiceError

    token = "example-private-token"
    dependencies[0].side_effect = failure(
        f"Unexpected upstream text containing {token}"
    )
    with pytest.raises(ServiceError, match=message) as error:
        service.import_issues("org/project", max_pages=1, token=token)
    assert token not in str(error.value)
    assert error.value.__suppress_context__
    assert error.value.__context__ is None
    assert token not in caplog.text


def test_missing_model_has_the_documented_v2_command(
    service: "IssuePilotService", dependencies: tuple[Mock, Mock, Mock, FakeDatabase]
) -> None:
    from issuepilot.service import ModelUnavailableError

    dependencies[1].side_effect = FileNotFoundError
    with pytest.raises(
        ModelUnavailableError, match="python -m scripts.evaluate_dataset_v2"
    ):
        service.prepare_review(_SELECTED, (_SELECTED, _CANDIDATE))
    dependencies[2].encode.assert_not_called()


@pytest.mark.parametrize(
    "decision,reply",
    [("approve", "Approved reply"), ("edit", "Edited reply"), ("reject", "")],
)
def test_saves_explicit_human_decisions(
    service: "IssuePilotService",
    dependencies: tuple[Mock, Mock, Mock, FakeDatabase],
    decision: str,
    reply: str,
) -> None:
    review = service.prepare_review(_SELECTED, (_SELECTED, _CANDIDATE))
    database = dependencies[3]
    assert not database.records

    receipt = service.save_review(review, decision, reply, " Optional note ")

    assert receipt.review_id == 1
    (record,) = database.records
    assert (
        record.repository,
        record.issue_number,
        record.predicted_category,
        record.confidence,
    ) == ("org/project", 17, "bug", 0.8)
    assert (record.decision, record.final_reply, record.note) == (
        decision,
        reply,
        " Optional note ",
    )
    assert record.created_at.tzinfo is UTC


def test_analytics_reuses_stored_history(service: "IssuePilotService") -> None:
    assert service.analytics().metrics["acceptance_rate"] == 0.0
    review = service.prepare_review(_SELECTED, (_SELECTED, _CANDIDATE))
    service.save_review(review, "approve", "Approved", None)
    service.save_review(review, "edit", "Edited", None)
    service.save_review(review, "reject", "", None)

    assert service.analytics().metrics == {
        "total": 3,
        "approve_count": 1,
        "edit_count": 1,
        "reject_count": 1,
        "accepted_count": 2,
        "acceptance_rate": 2 / 3,
    }


def test_reads_actual_v2_sections_and_keeps_missing_reports_unavailable(
    tmp_path: Path,
) -> None:
    from issuepilot.service import read_model_metrics

    report = tmp_path / "category_evaluation.json"
    assert read_model_metrics(report) is None
    report.write_text(
        json.dumps(
            {
                "dataset_version": "v2",
                "random_split": {"raw_text": {"accuracy": 0.8, "macro_f1": 0.7}},
                "leave_one_repository_out": {
                    "aggregate": {"accuracy": 0.6, "macro_f1": 0.5}
                },
            }
        ),
        encoding="utf-8",
    )
    metrics = read_model_metrics(report)
    assert metrics is not None
    assert metrics.random_holdout.macro_f1 == 0.7
    assert metrics.cross_repository.accuracy == 0.6


def test_apptest_import_review_save_and_keep_predictions_across_reruns(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    service: "IssuePilotService",
    dependencies: tuple[Mock, Mock, Mock, FakeDatabase],
) -> None:
    from issuepilot import service as service_module

    monkeypatch.setattr(service_module, "IssuePilotService", Mock(return_value=service))
    monkeypatch.setattr(service_module, "V2_REPORT_PATH", tmp_path / "missing.json")
    app = AppTest.from_file(str(_APP), default_timeout=10).run()
    assert "Import a repository" in app.tabs[1].info[0].value
    assert any("Model metrics unavailable" in item.value for item in app.tabs[2].info)
    app.text_input(key="repository").set_value("org/project")
    app.slider(key="max_pages").set_value(1)
    app.button(key="import_issues").click().run()
    assert not app.exception
    dependencies[1].assert_not_called()
    app.selectbox(key="selected_issue").select_index(0).run()
    assert not app.exception
    assert "unconfirmed" in app.tabs[1].subheader[0].value.lower()
    assert "steps to reproduce" in app.text_area(key="final_reply").value
    app.text_area(key="final_reply").set_value("My edited reply")
    app.radio(key="decision").set_value("Edit")
    assert not dependencies[3].records
    next(button for button in app.button if button.label == "Save review").click().run()
    assert not app.exception
    assert "Review #1 saved" in app.success[0].value
    assert dependencies[3].records[0].final_reply == "My edited reply"
    assert next(metric for metric in app.metric if metric.label == "Edits").value == "1"
    dependencies[1].assert_called_once()
    dependencies[2].encode.assert_called_once()


def test_apptest_shows_validation_and_missing_model_without_a_stack_trace(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    service: "IssuePilotService",
    dependencies: tuple[Mock, Mock, Mock, FakeDatabase],
) -> None:
    from issuepilot import service as service_module

    monkeypatch.setattr(service_module, "IssuePilotService", Mock(return_value=service))
    monkeypatch.setattr(service_module, "V2_REPORT_PATH", tmp_path / "missing.json")
    dependencies[1].side_effect = FileNotFoundError
    app = AppTest.from_file(str(_APP), default_timeout=10).run()

    app.text_input(key="repository").set_value("invalid")
    app.button(key="import_issues").click().run()
    assert "owner/repository" in app.tabs[0].error[0].value
    assert not app.exception
    dependencies[0].assert_not_called()

    app.text_input(key="repository").set_value("org/project")
    app.button(key="import_issues").click().run()
    app.selectbox(key="selected_issue").select_index(0).run()
    assert not app.exception
    assert "python -m scripts.evaluate_dataset_v2" in app.tabs[1].warning[0].value
    assert not app.tabs[1].text_area
    dependencies[2].encode.assert_not_called()
