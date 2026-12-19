"""Build a labelled issue dataset from explicitly selected public repositories."""

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from issuepilot.config import load_settings
from issuepilot.github_client import (
    GitHubAPIError,
    InvalidRepositoryError,
    fetch_issues,
    validate_repository,
)
from issuepilot.labels import TARGET_CATEGORIES, matching_target_categories

_DATASET_PATH = Path("data/generated/training_issues.json")


def _write_dataset(path: Path, dataset: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=path.parent) as temporary_dir:
        temporary_path = Path(temporary_dir) / path.name
        with temporary_path.open("w", encoding="utf-8") as file:
            json.dump(dataset, file, ensure_ascii=False, indent=2)
            file.write("\n")
        temporary_path.replace(path)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repositories", nargs="+", metavar="OWNER/REPOSITORY")
    parser.add_argument(
        "--max-pages",
        type=int,
        default=5,
        help="maximum pages per repository (default: 5)",
    )
    parser.add_argument(
        "--label-sample",
        nargs=3,
        action="append",
        default=[],
        metavar=("REPOSITORY", "LABEL", "PAGES"),
        help="supplement a listed repository with pages for an exact target label",
    )
    args = parser.parse_args(argv)
    if args.max_pages < 1:
        parser.error("--max-pages must be a positive integer.")

    sources: dict[str, str] = {}
    try:
        for value in args.repositories:
            repository = validate_repository(value)
            sources.setdefault(repository.casefold(), repository)
    except InvalidRepositoryError as error:
        parser.error(str(error))

    label_samples: list[tuple[str, str, int]] = []
    for source, label, page_limit in args.label_sample:
        repository = sources.get(source.casefold())
        if repository is None or not matching_target_categories((label,)):
            parser.error(
                "--label-sample requires a listed repository and a recognised target label."
            )
        try:
            pages = int(page_limit)
        except ValueError:
            parser.error("--label-sample pages must be a positive integer.")
        if pages < 1:
            parser.error("--label-sample pages must be a positive integer.")
        label_samples.append((repository, label, pages))

    repositories = list(sources.values())
    settings = load_settings()
    rows = []
    class_counts = dict.fromkeys(TARGET_CATEGORIES, 0)
    source_counts = {}
    for repository in repositories:
        try:
            issues = fetch_issues(
                repository, settings.github_token, max_pages=args.max_pages
            )
            by_number = {issue.number: issue for issue in issues}
            for source, label, pages in label_samples:
                if source == repository:
                    for issue in fetch_issues(
                        repository, settings.github_token, max_pages=pages, label=label
                    ):
                        by_number.setdefault(issue.number, issue)
        except GitHubAPIError as error:
            print(f"Could not fetch {repository}. {error}", file=sys.stderr)
            return 1
        missing = conflicting = retained = 0
        for issue in by_number.values():
            categories = matching_target_categories(issue.labels)
            if not categories:
                missing += 1
                continue
            if len(categories) > 1:
                conflicting += 1
                continue
            category = categories.pop()
            retained += 1
            class_counts[category] += 1
            rows.append(
                {
                    "repository": issue.repository,
                    "number": issue.number,
                    "title": issue.title,
                    "body": issue.body,
                    "category": category,
                }
            )
        source_counts[repository] = {
            "raw_issue_count": len(by_number),
            "retained_issue_count": retained,
            "excluded_missing_label_count": missing,
            "excluded_conflicting_label_count": conflicting,
        }

    raw_count = sum(counts["raw_issue_count"] for counts in source_counts.values())
    missing_count = sum(
        counts["excluded_missing_label_count"] for counts in source_counts.values()
    )
    conflicting_count = sum(
        counts["excluded_conflicting_label_count"] for counts in source_counts.values()
    )
    dataset = {
        "metadata": {
            "repositories": repositories,
            "retrieved_at": datetime.now(UTC).isoformat(),
            "max_pages": args.max_pages,
            "raw_issue_count": raw_count,
            "retained_issue_count": len(rows),
            "excluded_missing_label_count": missing_count,
            "excluded_conflicting_label_count": conflicting_count,
            "class_counts": class_counts,
            "source_counts": source_counts,
            "label_samples": [
                {"repository": source, "label": label, "max_pages": pages}
                for source, label, pages in label_samples
            ],
        },
        "issues": rows,
    }
    try:
        _write_dataset(_DATASET_PATH, dataset)
    except OSError:
        print(
            f"Could not write {_DATASET_PATH}. Check the output directory permissions.",
            file=sys.stderr,
        )
        return 1
    print(f"Wrote {_DATASET_PATH}.")
    print(f"Raw issues fetched: {raw_count}")
    print(f"Issues retained after label mapping: {len(rows)}")
    print(f"Missing target label: {missing_count}")
    print(f"Conflicting target labels: {conflicting_count}")
    for category, count in class_counts.items():
        print(f"{category}: {count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
