"""Train and evaluate the IssuePilot category model on a local labelled dataset."""

import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

import joblib
from sklearn import __version__ as sklearn_version
from sklearn.dummy import DummyClassifier
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_recall_fscore_support,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline

from issuepilot.classifier import build_pipeline, prepare_text
from issuepilot.labels import TARGET_CATEGORIES

_DATASET = Path("data/generated/training_issues.json")
_MODEL = Path("models/category_pipeline.joblib")
_REPORT = Path("reports/category_evaluation.json")
_PER_CLASS = Path("reports/category_per_class.csv")
_TEST_SIZE = 0.2
_RANDOM_STATE = 42
_MIN_CLASS_SIZE = 20


def _read_examples(path: Path) -> tuple[list[str], list[str]]:
    dataset = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(dataset, dict) or not isinstance(dataset.get("issues"), list):
        raise TypeError("The dataset must contain an issues list.")
    texts: list[str] = []
    categories: list[str] = []
    seen: set[tuple[str, int]] = set()
    for index, row in enumerate(dataset["issues"], start=1):
        if not isinstance(row, dict):
            raise TypeError(f"Invalid issue at dataset row {index}.")
        title, body = row.get("title"), row.get("body")
        category, repository, number = (
            row.get("category"),
            row.get("repository"),
            row.get("number"),
        )
        if (
            (title is not None and not isinstance(title, str))
            or (body is not None and not isinstance(body, str))
            or category not in TARGET_CATEGORIES
            or not isinstance(repository, str)
            or not repository
            or type(number) is not int
            or number < 1
        ):
            raise ValueError(f"Invalid issue at dataset row {index}.")
        identity = (repository.casefold(), number)
        if identity in seen:
            raise ValueError(f"Duplicate issue at dataset row {index}.")
        seen.add(identity)
        text = prepare_text(title, body)
        if not text:
            raise ValueError(f"Missing title and body at dataset row {index}.")
        texts.append(text)
        categories.append(category)
    return texts, categories


def _class_counts(categories: list[str]) -> dict[str, int]:
    counts = Counter(categories)
    return {category: counts[category] for category in TARGET_CATEGORIES}


def _scores(expected: list[str], predicted: list[str]) -> dict[str, float]:
    return {
        "accuracy": float(accuracy_score(expected, predicted)),
        "macro_f1": float(
            f1_score(
                expected,
                predicted,
                labels=TARGET_CATEGORIES,
                average="macro",
                zero_division=0,
            )
        ),
    }


def _write_artifacts(
    pipeline: Pipeline,
    report: dict[str, object],
    per_class: dict[str, dict[str, float | int]],
) -> None:
    _MODEL.parent.mkdir(parents=True, exist_ok=True)
    _REPORT.parent.mkdir(parents=True, exist_ok=True)
    with (
        TemporaryDirectory(dir=_MODEL.parent) as model_dir,
        TemporaryDirectory(dir=_REPORT.parent) as report_dir,
    ):
        staged_model = Path(model_dir) / _MODEL.name
        staged_json = Path(report_dir) / _REPORT.name
        staged_csv = Path(report_dir) / _PER_CLASS.name
        joblib.dump(pipeline, staged_model)
        staged_json.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        with staged_csv.open("w", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(
                file, fieldnames=["category", "precision", "recall", "f1", "support"]
            )
            writer.writeheader()
            writer.writerows(
                {"category": category, **metrics}
                for category, metrics in per_class.items()
            )
        staged_model.replace(_MODEL)
        staged_csv.replace(_PER_CLASS)
        staged_json.replace(_REPORT)


def _train_and_evaluate(dataset_path: Path) -> None:
    texts, categories = _read_examples(dataset_path)
    counts = _class_counts(categories)
    insufficient = [
        f"{category}={count}"
        for category, count in counts.items()
        if count < _MIN_CLASS_SIZE
    ]
    if insufficient:
        raise ValueError(
            f"Each category needs at least {_MIN_CLASS_SIZE} issues. Insufficient counts: {', '.join(insufficient)}."
        )

    X_train, X_test, y_train, y_test = train_test_split(
        texts,
        categories,
        test_size=_TEST_SIZE,
        random_state=_RANDOM_STATE,
        stratify=categories,
    )
    baseline = DummyClassifier(strategy="most_frequent").fit(X_train, y_train)
    baseline_predictions = baseline.predict(X_test).tolist()
    pipeline = build_pipeline().fit(X_train, y_train)
    predictions = pipeline.predict(X_test).tolist()
    precision, recall, f1, support = precision_recall_fscore_support(
        y_test, predictions, labels=TARGET_CATEGORIES, zero_division=0
    )
    per_class = {
        category: {
            "precision": float(p),
            "recall": float(r),
            "f1": float(f),
            "support": int(s),
        }
        for category, p, r, f, s in zip(
            TARGET_CATEGORIES, precision, recall, f1, support, strict=True
        )
    }
    report = {
        "dataset_path": str(dataset_path),
        "scikit_learn_version": sklearn_version,
        "dataset_row_count": len(texts),
        "train_size": len(X_train),
        "test_size": len(X_test),
        "test_fraction": _TEST_SIZE,
        "random_state": _RANDOM_STATE,
        "class_counts": counts,
        "train_class_counts": _class_counts(y_train),
        "test_class_counts": _class_counts(y_test),
        "baseline": {
            "majority_category": baseline_predictions[0],
            **_scores(y_test, baseline_predictions),
        },
        "model": _scores(y_test, predictions),
        "per_class": per_class,
        "confusion_matrix": {
            "labels": list(TARGET_CATEGORIES),
            "matrix": confusion_matrix(
                y_test, predictions, labels=TARGET_CATEGORIES
            ).tolist(),
        },
    }
    _write_artifacts(pipeline, report, per_class)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dataset",
        type=Path,
        default=_DATASET,
        help=f"labelled JSON dataset (default: {_DATASET})",
    )
    args = parser.parse_args(argv)
    try:
        _train_and_evaluate(args.dataset)
    except (OSError, TypeError, ValueError) as error:
        print(f"Training failed. {error}", file=sys.stderr)
        return 1
    print(f"Saved {_MODEL}, {_REPORT}, and {_PER_CLASS}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
