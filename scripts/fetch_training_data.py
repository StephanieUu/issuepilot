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
from issuepilot.labels import map_target_category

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

    repositories = list(sources.values())
    settings = load_settings()
    rows = []
    raw_count = 0
    for repository in repositories:
        try:
            issues = fetch_issues(
                repository, settings.github_token, max_pages=args.max_pages
            )
        except GitHubAPIError as error:
            print(f"Could not fetch {repository}. {error}", file=sys.stderr)
            return 1
        raw_count += len(issues)
        for issue in issues:
            category = map_target_category(issue.labels)
            if category is not None:
                rows.append(
                    {
                        "repository": issue.repository,
                        "number": issue.number,
                        "title": issue.title,
                        "body": issue.body,
                        "category": category,
                    }
                )

    dataset = {
        "metadata": {
            "repositories": repositories,
            "retrieved_at": datetime.now(UTC).isoformat(),
            "max_pages": args.max_pages,
            "raw_issue_count": raw_count,
            "retained_issue_count": len(rows),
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
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
