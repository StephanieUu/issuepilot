"""Audit the saved category evaluation without replacing its model or reports."""

import json
import re
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

import joblib
from sklearn import __version__ as sklearn_version
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score
from sklearn.model_selection import train_test_split

from issuepilot.classifier import build_pipeline, prepare_text
from issuepilot.labels import TARGET_CATEGORIES

_DATASET = Path("data/generated/training_issues.json")
_EVALUATION = Path("reports/category_evaluation.json")
_MODEL = Path("models/category_pipeline.joblib")
_AUDIT = Path("reports/category_robustness_audit.json")
_MARKERS = {
    phrase: re.compile(rf"\b{re.escape(phrase)}\b", re.IGNORECASE)
    for phrase in ("bug report", "feature request", "documentation", "usage question")
}


@dataclass(frozen=True)
class AuditIssue:
    repository: str
    category: str
    text: str

    @classmethod
    def from_row(cls, row: dict[str, str | None]) -> "AuditIssue":
        repository, category = row["repository"], row["category"]
        if not repository or category not in TARGET_CATEGORIES:
            raise ValueError(
                "Every audit row needs a repository and a target category."
            )
        return cls(
            repository.casefold(),
            category,
            prepare_text(row.get("title"), row.get("body")),
        )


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


def source_matrix(
    rows: list[AuditIssue], repositories: list[str]
) -> dict[str, dict[str, int]]:
    matrix = {
        repository: dict.fromkeys(TARGET_CATEGORIES, 0) for repository in repositories
    }
    for row in rows:
        matrix[row.repository][row.category] += 1
    return matrix


def reconstruct_split(
    rows: list[AuditIssue], report: dict
) -> tuple[list[int], list[int]]:
    categories = [row.category for row in rows]
    train, test = train_test_split(
        list(range(len(rows))),
        test_size=report["test_fraction"],
        random_state=report["random_state"],
        stratify=categories,
    )
    observed = {
        "dataset_row_count": len(rows),
        "class_counts": _class_counts(categories),
        "train_size": len(train),
        "test_size": len(test),
        "train_class_counts": _class_counts([categories[index] for index in train]),
        "test_class_counts": _class_counts([categories[index] for index in test]),
    }
    if any(report[key] != value for key, value in observed.items()):
        raise ValueError("The dataset does not reproduce the saved split counts.")
    return train, test


def exact_duplicates(
    rows: list[AuditIssue], train: list[int], test: list[int]
) -> dict[str, object]:
    grouped: dict[str, list[int]] = defaultdict(list)
    for index, row in enumerate(rows):
        grouped[sha256(row.text.encode("utf-8")).hexdigest()].append(index)

    train_set, test_set = set(train), set(test)
    groups = [
        {
            "sha256": digest,
            "train_indices": sorted(train_set.intersection(indices)),
            "test_indices": sorted(test_set.intersection(indices)),
        }
        for digest, indices in grouped.items()
        if len(indices) > 1
    ]
    cross_split = [
        group for group in groups if group["train_indices"] and group["test_indices"]
    ]
    return {
        "duplicate_group_count": len(groups),
        "duplicate_row_count": sum(
            len(group) for group in grouped.values() if len(group) > 1
        ),
        "cross_split_group_count": len(cross_split),
        "cross_split_row_count": sum(
            len(group["train_indices"]) + len(group["test_indices"])
            for group in cross_split
        ),
        "cross_split_test_row_count": sum(
            len(group["test_indices"]) for group in cross_split
        ),
        "groups": groups,
    }


def repository_only(
    rows: list[AuditIssue], train: list[int], test: list[int]
) -> dict[str, object]:
    by_repository: dict[str, Counter[str]] = defaultdict(Counter)
    training_counts: Counter[str] = Counter()
    for index in train:
        row = rows[index]
        by_repository[row.repository][row.category] += 1
        training_counts[row.category] += 1

    category_by_repository = {
        repository: max(TARGET_CATEGORIES, key=counts.__getitem__)
        for repository, counts in sorted(by_repository.items())
    }
    fallback = max(TARGET_CATEGORIES, key=training_counts.__getitem__)
    expected = [rows[index].category for index in test]
    slugs = [rows[index].repository for index in test]
    predicted = [
        category_by_repository.get(repository, fallback) for repository in slugs
    ]
    return {
        "purpose": "Repository-only confounding diagnostic",
        "method": "Most frequent training target per repository; alphabetic ties; global training majority for unseen slugs",
        "category_by_repository": category_by_repository,
        "fallback_category": fallback,
        "unseen_repository_test_rows": sum(
            slug not in category_by_repository for slug in slugs
        ),
        **_scores(expected, predicted),
    }


def leave_one_repository_out(
    rows: list[AuditIssue],
    repositories: list[str],
    *,
    require_all_classes: bool = False,
) -> dict[str, object]:
    folds = []
    pooled_expected: list[str] = []
    pooled_predicted: list[str] = []
    for repository in repositories:
        train = [row for row in rows if row.repository != repository]
        test = [row for row in rows if row.repository == repository]
        train_labels = [row.category for row in train]
        expected = [row.category for row in test]
        train_classes = sorted(set(train_labels))
        fold = {
            "held_out_repository": repository,
            "train_size": len(train),
            "test_size": len(test),
            "train_classes": train_classes,
            "test_classes": sorted(set(expected)),
            "class_support": _class_counts(expected),
            "missing_train_classes": [
                category
                for category in TARGET_CATEGORIES
                if category not in train_classes
            ],
            "accuracy": None,
            "macro_f1": None,
        }
        if not test:
            fold.update(
                status="no_test_rows",
                reason="The repository has no retained test rows.",
            )
        elif require_all_classes and fold["missing_train_classes"]:
            fold.update(
                status="invalid_missing_classes",
                reason="Training must contain all four target classes.",
            )
        elif len(train_classes) < 2:
            fold.update(
                status="failed",
                reason="Logistic Regression requires at least two training classes.",
            )
        else:
            try:
                pipeline = build_pipeline().fit(
                    [row.text for row in train], train_labels
                )
                predicted = pipeline.predict([row.text for row in test]).tolist()
            except ValueError as error:
                fold.update(status="failed", reason=str(error))
            else:
                fold.update(status="evaluated", **_scores(expected, predicted))
                pooled_expected.extend(expected)
                pooled_predicted.extend(predicted)
        folds.append(fold)

    return {
        "folds": folds,
        "aggregate": {
            "test_size": len(pooled_expected),
            "class_support": _class_counts(pooled_expected),
            **(
                _scores(pooled_expected, pooled_predicted)
                if pooled_expected
                else {"accuracy": None, "macro_f1": None}
            ),
        },
    }


def template_markers(rows: list[AuditIssue]) -> dict[str, dict[str, int]]:
    counts = {
        category: dict.fromkeys((*_MARKERS, "any_marker"), 0)
        for category in TARGET_CATEGORIES
    }
    for row in rows:
        found = [
            phrase for phrase, pattern in _MARKERS.items() if pattern.search(row.text)
        ]
        for phrase in found:
            counts[row.category][phrase] += 1
        counts[row.category]["any_marker"] += bool(found)
    return counts


def _audit_saved_evaluation() -> dict[str, object]:
    dataset = json.loads(_DATASET.read_text(encoding="utf-8"))
    evaluation = json.loads(_EVALUATION.read_text(encoding="utf-8"))
    if evaluation["scikit_learn_version"] != sklearn_version:
        raise ValueError(
            "Use the scikit-learn version recorded in the saved evaluation."
        )
    rows = [AuditIssue.from_row(row) for row in dataset["issues"]]
    repositories = [
        repository.casefold() for repository in dataset["metadata"]["repositories"]
    ]
    train, test = reconstruct_split(rows, evaluation)

    # Read the locally generated Milestone 3 pipeline only to verify the reconstructed split.
    saved_pipeline = joblib.load(_MODEL)
    expected = [rows[index].category for index in test]
    predicted = saved_pipeline.predict([rows[index].text for index in test]).tolist()
    matrix = confusion_matrix(expected, predicted, labels=TARGET_CATEGORIES).tolist()
    if (
        matrix != evaluation["confusion_matrix"]["matrix"]
        or _scores(expected, predicted) != evaluation["model"]
    ):
        raise ValueError(
            "The saved pipeline does not reproduce the original held-out evaluation."
        )

    return {
        "dataset_path": _DATASET.as_posix(),
        "retrieved_at": dataset["metadata"]["retrieved_at"],
        "random_split": {
            "random_state": evaluation["random_state"],
            "test_fraction": evaluation["test_fraction"],
            "train_indices": train,
            "test_indices": test,
            "verified_saved_model_scores": evaluation["model"],
        },
        "source_by_category": source_matrix(rows, repositories),
        "exact_duplicates": exact_duplicates(rows, train, test),
        "repository_only": repository_only(rows, train, test),
        "leave_one_repository_out": leave_one_repository_out(rows, repositories),
        "template_markers": template_markers(rows),
    }


def main() -> int:
    try:
        report = _audit_saved_evaluation()
        with TemporaryDirectory(dir=_AUDIT.parent) as temp_dir:
            staged = Path(temp_dir) / _AUDIT.name
            staged.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
            staged.replace(_AUDIT)
    except (OSError, KeyError, ValueError) as error:
        print(f"Audit failed. {error}", file=sys.stderr)
        return 1
    print(f"Saved {_AUDIT}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
