"""Evaluate the v2 dataset without replacing any v1 artifact."""

import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import joblib
from sklearn import __version__ as sklearn_version
from sklearn.metrics import confusion_matrix
from sklearn.model_selection import train_test_split

from issuepilot.classifier import build_pipeline
from issuepilot.labels import TARGET_CATEGORIES
from scripts.audit_category_model import (
    _MARKERS,
    AuditIssue,
    _class_counts,
    _scores,
    exact_duplicates,
    leave_one_repository_out,
    repository_only,
    source_matrix,
    template_markers,
)
from scripts.build_dataset_v2 import DATASET_PATH, DESIGN_REPORT, validate_distribution
from scripts.train_model import _RANDOM_STATE, _TEST_SIZE

MODEL_PATH = Path("models/v2/category_pipeline.joblib")
REPORT_PATH = Path("reports/v2/category_evaluation.json")


def mask_markers(text: str) -> str:
    """Replace explicit phrases in the evaluation-only text variant."""
    for pattern in _MARKERS.values():
        text = pattern.sub("[marker]", text)
    return text


def main() -> int:
    try:
        dataset = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
        design = json.loads(DESIGN_REPORT.read_text(encoding="utf-8"))
        metadata = dataset["metadata"]
        if metadata != design or metadata["version"] != "v2":
            raise ValueError("The latest collection and saved v2 dataset do not match.")
        rows = [AuditIssue.from_row(row) for row in dataset["issues"]]
        repositories = metadata["repositories"]
        matrix = source_matrix(rows, repositories)
        errors = validate_distribution(matrix)
        if errors:
            raise ValueError(
                "\n".join(errors) + f"\nSource-by-category matrix: {matrix}"
            )

        categories = [row.category for row in rows]
        train, test = train_test_split(
            list(range(len(rows))),
            test_size=_TEST_SIZE,
            random_state=_RANDOM_STATE,
            stratify=categories,
        )
        y_train = [categories[index] for index in train]
        y_test = [categories[index] for index in test]
        texts = [row.text for row in rows]
        masked = [mask_markers(text) for text in texts]
        raw_pipeline = build_pipeline().fit([texts[index] for index in train], y_train)
        masked_pipeline = build_pipeline().fit(
            [masked[index] for index in train], y_train
        )
        raw_predictions = raw_pipeline.predict(
            [texts[index] for index in test]
        ).tolist()
        masked_predictions = masked_pipeline.predict(
            [masked[index] for index in test]
        ).tolist()
        evaluation = {
            "dataset_version": "v2",
            "dataset_retrieved_at": metadata["retrieved_at"],
            "scikit_learn_version": sklearn_version,
            "distribution_constraints_passed": True,
            "dataset_row_count": len(rows),
            "source_by_category": matrix,
            "exact_duplicates": exact_duplicates(rows, train, test),
            "random_split": {
                "train_size": len(train),
                "test_size": len(test),
                "train_indices": train,
                "test_indices": test,
                "train_class_counts": _class_counts(y_train),
                "test_class_counts": _class_counts(y_test),
                "test_fraction": _TEST_SIZE,
                "random_state": _RANDOM_STATE,
                "raw_text": _scores(y_test, raw_predictions),
                "marker_masked": _scores(y_test, masked_predictions),
                "confusion_labels": list(TARGET_CATEGORIES),
                "raw_confusion_matrix": confusion_matrix(
                    y_test, raw_predictions, labels=TARGET_CATEGORIES
                ).tolist(),
                "masked_confusion_matrix": confusion_matrix(
                    y_test, masked_predictions, labels=TARGET_CATEGORIES
                ).tolist(),
            },
            "repository_only": repository_only(rows, train, test),
            "leave_one_repository_out": leave_one_repository_out(
                rows, repositories, require_all_classes=True
            ),
            "template_markers": template_markers(rows),
        }
        MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
        REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
        with (
            TemporaryDirectory(dir=MODEL_PATH.parent) as model_dir,
            TemporaryDirectory(dir=REPORT_PATH.parent) as report_dir,
        ):
            staged_model = Path(model_dir) / MODEL_PATH.name
            staged_report = Path(report_dir) / REPORT_PATH.name
            joblib.dump(raw_pipeline, staged_model)
            staged_report.write_text(
                json.dumps(evaluation, indent=2) + "\n", encoding="utf-8"
            )
            staged_model.replace(MODEL_PATH)
            staged_report.replace(REPORT_PATH)
    except (OSError, KeyError, ValueError) as error:
        print(f"V2 evaluation failed. {error}", file=sys.stderr)
        return 1
    print(f"Saved {MODEL_PATH} and {REPORT_PATH}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
