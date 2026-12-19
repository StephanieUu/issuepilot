import json
import runpy
import sys
from collections.abc import Callable
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import Mock

import pytest
import requests

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "fetch_training_data.py"
OUTPUT = Path("data/generated/training_issues.json")
PUBLIC = {"private": False, "visibility": "public"}


def run_script(monkeypatch: pytest.MonkeyPatch, *args: str) -> object:
    monkeypatch.setattr(sys, "argv", [str(SCRIPT), *args])
    with pytest.raises(SystemExit) as exit_info:
        runpy.run_path(str(SCRIPT), run_name="__main__")
    return exit_info.value.code


def api_issue(repo: str, number: int, labels: list[str]) -> dict[str, object]:
    return {
        "number": number,
        "title": "Test issue",
        "body": "Notify @mock-reporter at reporter@example.test with test-secret.",
        "labels": [{"name": label} for label in labels],
        "state": "open",
        "html_url": f"https://github.com/{repo}/issues/{number}",
        "user": {"login": "mock-reporter", "email": "reporter@example.test"},
        "comments": ["mock comment text"],
        "token": "mock response token",
    }


def test_cli_writes_filtered_dataset_and_source_metadata(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    github_get: Mock,
    github_response: Callable[..., requests.Response],
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("GITHUB_TOKEN", "test-secret")
    first, second = "test-org/first", "test-org/second"
    github_get.side_effect = [
        github_response(PUBLIC),
        github_response(
            [
                api_issue(first, 1, ["bug"]),
                api_issue(first, 2, ["question", "bug"]),
                {"pull_request": {}},
            ]
        ),
        github_response(PUBLIC),
        github_response(
            [
                api_issue(second, 1, ["needs-triage"]),
                api_issue(second, 2, ["Feature", "enhancement"]),
            ]
        ),
    ]

    assert (
        run_script(monkeypatch, first, second, first.upper(), "--max-pages", "1") == 0
    )

    text = OUTPUT.read_text(encoding="utf-8")
    dataset = json.loads(text)
    assert dataset["issues"] == [
        {
            "repository": first,
            "number": 1,
            "title": "Test issue",
            "body": "Notify [redacted] at [redacted] with [redacted].",
            "category": "bug",
        },
        {
            "repository": second,
            "number": 2,
            "title": "Test issue",
            "body": "Notify [redacted] at [redacted] with [redacted].",
            "category": "feature",
        },
    ]
    metadata = dataset["metadata"]
    assert metadata["repositories"] == [first, second]
    assert metadata["max_pages"] == 1
    assert metadata["raw_issue_count"] == 4
    assert metadata["retained_issue_count"] == 2
    assert metadata["excluded_missing_label_count"] == 1
    assert metadata["excluded_conflicting_label_count"] == 1
    assert metadata["class_counts"] == {
        "bug": 1,
        "documentation": 0,
        "feature": 1,
        "question": 0,
    }
    assert metadata["source_counts"] == {
        first: {
            "raw_issue_count": 2,
            "retained_issue_count": 1,
            "excluded_missing_label_count": 0,
            "excluded_conflicting_label_count": 1,
        },
        second: {
            "raw_issue_count": 2,
            "retained_issue_count": 1,
            "excluded_missing_label_count": 1,
            "excluded_conflicting_label_count": 0,
        },
    }
    stdout = capsys.readouterr().out
    assert "Raw issues fetched: 4" in stdout
    assert "Issues retained after label mapping: 2" in stdout
    assert "Missing target label: 1" in stdout
    assert "Conflicting target labels: 1" in stdout
    assert "documentation: 0" in stdout
    assert datetime.fromisoformat(metadata["retrieved_at"]).utcoffset() == timedelta(0)
    for private_value in (
        "mock-reporter",
        "reporter@example.test",
        "test-secret",
        "mock comment text",
        "mock response token",
    ):
        assert private_value not in text
    assert github_get.call_count == 4
    assert (
        github_get.call_args.kwargs["headers"]["Authorization"] == "Bearer test-secret"
    )


def test_cli_validates_all_inputs_before_fetching(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    github_get: Mock,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.chdir(tmp_path)

    assert run_script(monkeypatch, "test-org/first", "invalid") == 2
    assert "owner/repository" in capsys.readouterr().err
    github_get.assert_not_called()
    assert not OUTPUT.exists()


def test_cli_preserves_existing_dataset_if_a_repository_fails(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    github_get: Mock,
    github_response: Callable[..., requests.Response],
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.chdir(tmp_path)
    first, second = "test-org/first", "test-org/second"
    OUTPUT.parent.mkdir(parents=True)
    OUTPUT.write_text("previous dataset", encoding="utf-8")
    github_get.side_effect = [
        github_response(PUBLIC),
        github_response([api_issue(first, 1, ["bug"])]),
        github_response({"message": "untrusted response text"}, 404),
    ]

    assert run_script(monkeypatch, first, second) == 1
    error = capsys.readouterr().err
    assert "not found" in error
    assert "untrusted response text" not in error
    assert OUTPUT.read_text(encoding="utf-8") == "previous dataset"


def test_cli_supplements_one_label_without_counting_an_issue_twice(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    github_get: Mock,
    github_response: Callable[..., requests.Response],
) -> None:
    monkeypatch.chdir(tmp_path)
    repo = "test-org/first"
    existing = api_issue(repo, 1, ["Question"])
    github_get.side_effect = [
        github_response(PUBLIC),
        github_response([existing]),
        github_response(PUBLIC),
        github_response([existing, api_issue(repo, 2, ["Question"])]),
    ]

    assert run_script(monkeypatch, repo, "--label-sample", repo, "Question", "1") == 0

    dataset = json.loads(OUTPUT.read_text(encoding="utf-8"))
    assert [issue["number"] for issue in dataset["issues"]] == [1, 2]
    assert dataset["metadata"]["raw_issue_count"] == 2
    assert dataset["metadata"]["label_samples"] == [
        {"repository": repo, "label": "Question", "max_pages": 1}
    ]
    assert github_get.call_args.kwargs["params"] == {
        "state": "all",
        "per_page": 100,
        "page": 1,
        "labels": "Question",
    }
