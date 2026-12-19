import csv
import json
import runpy
import sys
from importlib import import_module
from pathlib import Path
from unittest.mock import Mock

import joblib
import pytest
from sklearn import model_selection
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression


@pytest.mark.parametrize(
    ("title", "body", "expected"),
    [
        ("  Toolbar error ", " Reopen settings.  ", "Toolbar error\nReopen settings."),
        (None, " body text ", "body text"),
        ("title text", None, "title text"),
        (" \t", "", ""),
        (None, None, ""),
    ],
)
def test_prepare_text(title: str | None, body: str | None, expected: str) -> None:
    from issuepilot.classifier import prepare_text

    assert prepare_text(title, body) == expected


def test_build_pipeline_uses_specified_estimators() -> None:
    from issuepilot.classifier import build_pipeline

    pipeline = build_pipeline()
    vectorizer, model = (step for _, step in pipeline.steps)

    assert type(vectorizer) is TfidfVectorizer
    assert (
        vectorizer.get_params()
        == TfidfVectorizer(
            ngram_range=(1, 2), min_df=2, max_features=30000
        ).get_params()
    )
    assert type(model) is LogisticRegression
    assert (
        model.get_params()
        == LogisticRegression(
            max_iter=1000, class_weight="balanced", random_state=42
        ).get_params()
    )


def test_predict_issue_rejects_empty_text() -> None:
    from issuepilot.classifier import build_pipeline, predict_issue

    with pytest.raises(ValueError, match="title or body"):
        predict_issue(build_pipeline(), " \n", None)


def test_predict_issue_reports_the_model_probabilities() -> None:
    classifier = import_module("issuepilot.classifier")
    pipeline = classifier.build_pipeline().fit(
        ["failure crash"] * 3
        + ["request support new feature"] * 2
        + ["reference documentation"] * 2
        + ["question how"] * 2,
        ["bug"] * 3 + ["feature"] * 2 + ["documentation"] * 2 + ["question"] * 2,
    )

    prediction = classifier.predict_issue(pipeline, "Crash", "failure")

    assert isinstance(prediction, classifier.Prediction)
    assert prediction.category == "bug"
    assert 0 <= prediction.confidence <= 1
    assert list(prediction.probabilities) == [
        "bug",
        "documentation",
        "feature",
        "question",
    ]
    assert list(prediction.probabilities.values()) == pytest.approx(
        pipeline.predict_proba(["Crash\nfailure"])[0]
    )
    assert prediction.confidence == prediction.probabilities[prediction.category]


def _write_training_fixture(path: Path, counts: dict[str, int]) -> None:
    words = {
        "bug": "failure crash",
        "documentation": "reference manual",
        "feature": "provide enhancement",
        "question": "clarification answer",
    }
    rows = [
        {
            "repository": "test/fixture",
            "number": number,
            "category": category,
            "title": words[category],
            "body": None,
        }
        for number, category in enumerate(
            (category for category, count in counts.items() for _ in range(count)),
            start=1,
        )
    ]
    path.write_text(json.dumps({"issues": rows}), encoding="utf-8")


def _run_training_cli(monkeypatch: pytest.MonkeyPatch, dataset: Path) -> object:
    script = Path(__file__).resolve().parents[1] / "scripts" / "train_model.py"
    monkeypatch.setattr(sys, "argv", [str(script), "--dataset", str(dataset)])
    with pytest.raises(SystemExit) as exit_info:
        runpy.run_path(str(script), run_name="__main__")
    return exit_info.value.code


def test_training_cli_saves_reproducible_held_out_metrics(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from issuepilot.classifier import predict_issue

    monkeypatch.chdir(tmp_path)
    dataset = tmp_path / "fixture.json"
    counts = {"bug": 30, "documentation": 20, "feature": 25, "question": 20}
    _write_training_fixture(dataset, counts)
    split = Mock(wraps=model_selection.train_test_split)
    monkeypatch.setattr(model_selection, "train_test_split", split)

    assert _run_training_cli(monkeypatch, dataset) == 0
    assert split.call_args.kwargs["test_size"] == 0.2
    assert split.call_args.kwargs["random_state"] == 42
    assert split.call_args.kwargs["stratify"] == split.call_args.args[1]

    path = Path("reports/category_evaluation.json")
    report = json.loads(path.read_text(encoding="utf-8"))
    assert report["class_counts"] == counts
    assert report["dataset_row_count"] == 95
    assert report["train_size"] == 76
    assert report["test_size"] == 19
    assert report["train_class_counts"] == {
        "bug": 24,
        "documentation": 16,
        "feature": 20,
        "question": 16,
    }
    test_counts = {"bug": 6, "documentation": 4, "feature": 5, "question": 4}
    assert report["test_class_counts"] == test_counts
    assert report["baseline"]["majority_category"] == "bug"
    assert report["baseline"]["accuracy"] == pytest.approx(6 / 19)
    assert report["baseline"]["macro_f1"] == pytest.approx((2 * 6 / (19 + 6)) / 4)
    assert report["model"] == {"accuracy": 1.0, "macro_f1": 1.0}
    assert report["confusion_matrix"] == {
        "labels": list(test_counts),
        "matrix": [[6, 0, 0, 0], [0, 4, 0, 0], [0, 0, 5, 0], [0, 0, 0, 4]],
    }
    assert report["per_class"] == {
        category: {"precision": 1.0, "recall": 1.0, "f1": 1.0, "support": count}
        for category, count in test_counts.items()
    }
    with Path("reports/category_per_class.csv").open(
        encoding="utf-8", newline=""
    ) as file:
        saved_rows = list(csv.DictReader(file))
    assert [row["category"] for row in saved_rows] == list(test_counts)
    assert [int(row["support"]) for row in saved_rows] == list(test_counts.values())
    pipeline = joblib.load("models/category_pipeline.joblib")
    assert predict_issue(pipeline, "reference manual", None).category == "documentation"

    assert _run_training_cli(monkeypatch, dataset) == 0
    assert json.loads(path.read_text(encoding="utf-8")) == report


def test_training_cli_reports_all_classes_below_twenty_before_fitting(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(tmp_path)
    dataset = tmp_path / "fixture.json"
    _write_training_fixture(dataset, {"bug": 20, "documentation": 19, "feature": 20})

    assert _run_training_cli(monkeypatch, dataset) == 1
    error = capsys.readouterr().err
    assert "at least 20" in error
    assert "documentation=19" in error
    assert "question=0" in error
    assert not Path("models").exists()
    assert not Path("reports").exists()
