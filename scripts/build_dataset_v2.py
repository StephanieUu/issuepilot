"""Collect a capped, repository-diverse dataset from the v2 label manifest."""

import json
import sys
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import TypedDict

from issuepilot.config import load_settings
from issuepilot.domain import GitHubIssue
from issuepilot.github_client import GitHubAPIError, fetch_issues
from issuepilot.labels import TARGET_CATEGORIES
from scripts.fetch_training_data import _write_dataset
from scripts.inventory_github_labels import INVENTORY_PATH

MANIFEST_PATH = Path("docs/DATA_SOURCES_V2.json")
DATASET_PATH = Path("data/generated/v2/training_issues.json")
DESIGN_REPORT = Path("reports/v2/source_distribution.json")
CELL_CAP = 50
MIN_CLASS_SIZE = 40
SourceManifest = dict[str, dict[str, dict[str, int]]]


class DatasetRow(TypedDict):
    repository: str
    number: int
    title: str
    body: str
    category: str


def balance_issues(
    issues: list[GitHubIssue], manifest: SourceManifest
) -> tuple[list[DatasetRow], int]:
    label_maps = {
        repository: {
            name.strip().casefold(): category
            for category, queries in categories.items()
            for name in queries
        }
        for repository, categories in manifest.items()
    }
    # Labels from overlapping queries are merged before assigning a category.
    by_issue: dict[tuple[str, int], list[GitHubIssue]] = defaultdict(list)
    for issue in issues:
        by_issue[issue.repository, issue.number].append(issue)

    cells: dict[tuple[str, str], list[GitHubIssue]] = defaultdict(list)
    conflicts = 0
    for (repository, _), versions in by_issue.items():
        label_map = label_maps[repository]
        labels = {
            label.strip().casefold() for issue in versions for label in issue.labels
        }
        categories = {label_map[label] for label in labels & label_map.keys()}
        if len(categories) > 1:
            conflicts += 1
        elif categories:
            issue = min(versions, key=lambda version: (version.title, version.body))
            cells[repository, categories.pop()].append(issue)

    rows: list[DatasetRow] = []
    for category in TARGET_CATEGORIES:
        capped = {
            repo: sorted(
                cells[repo, category], key=lambda issue: issue.number, reverse=True
            )[:CELL_CAP]
            for repo in sorted(manifest)
        }
        total = sum(map(len, capped.values()))
        for repo, candidates in capped.items():
            # A source cannot outnumber all other sources combined in this category.
            for issue in candidates[: total - len(candidates)]:
                rows.append(
                    {
                        "repository": repo,
                        "number": issue.number,
                        "title": issue.title,
                        "body": issue.body,
                        "category": category,
                    }
                )
    return rows, conflicts


def validate_distribution(matrix: dict[str, dict[str, int]]) -> list[str]:
    errors = []
    for repo, counts in matrix.items():
        if sum(count > 0 for count in counts.values()) < 2:
            errors.append(f"{repo} contributes to fewer than two categories.")
    for category in TARGET_CATEGORIES:
        counts = {repo: values[category] for repo, values in matrix.items()}
        total = sum(counts.values())
        if total < MIN_CLASS_SIZE:
            errors.append(f"{category} has {total} rows, below the minimum of 40.")
        if sum(count > 0 for count in counts.values()) < 2:
            errors.append(f"{category} needs issues from at least two repositories.")
        for repo, count in counts.items():
            if count > CELL_CAP:
                errors.append(f"{repo} × {category} exceeds 50 issues.")
            if count * 2 > total:
                errors.append(
                    f"{repo} × {category} contributes more than 50% of the category."
                )
    return errors


def _read_manifest() -> tuple[SourceManifest, str]:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    inventory = json.loads(INVENTORY_PATH.read_text(encoding="utf-8"))
    for repository, categories in manifest.items():
        names = {label["name"] for label in inventory["repositories"][repository]}
        assigned: set[str] = set()
        if set(categories) != set(TARGET_CATEGORIES):
            raise ValueError(
                f"Manifest must list all target categories for {repository}."
            )
        for queries in categories.values():
            for label, pages in queries.items():
                if (
                    label not in names
                    or label.casefold() in assigned
                    or type(pages) is not int
                    or pages < 1
                ):
                    raise ValueError(
                        f"Invalid or ambiguous manifest query for {repository} and {label}."
                    )
                assigned.add(label.casefold())
    return manifest, inventory["retrieved_at"]


def main() -> int:
    try:
        manifest, inventory_retrieved_at = _read_manifest()
        token = load_settings().github_token
        issues = []
        query_counts = []
        for repo, categories in manifest.items():
            known_labels = {
                label for queries in categories.values() for label in queries
            }
            for category, queries in categories.items():
                for label, pages in queries.items():
                    found = fetch_issues(
                        repo,
                        token,
                        max_pages=pages,
                        label=label,
                        known_labels=known_labels,
                    )
                    issues.extend(found)
                    query_counts.append(
                        {
                            "repository": repo,
                            "category": category,
                            "label": label,
                            "max_pages": pages,
                            "issues_fetched": len(found),
                        }
                    )
                    print(f"{repo} × {label}: {len(found)} issues", flush=True)
        rows, conflicts = balance_issues(issues, manifest)
        matrix = {repo: dict.fromkeys(TARGET_CATEGORIES, 0) for repo in manifest}
        for row in rows:
            matrix[row["repository"]][row["category"]] += 1
        errors = validate_distribution(matrix)
        metadata = {
            "version": "v2",
            "retrieved_at": datetime.now(UTC).isoformat(),
            "inventory_retrieved_at": inventory_retrieved_at,
            "repositories": list(manifest),
            "label_manifest": manifest,
            "source_by_category": matrix,
            "retained_issue_count": len(rows),
            "raw_unique_issue_count": len(
                {(issue.repository, issue.number) for issue in issues}
            ),
            "excluded_conflicting_label_count": conflicts,
            "queries": query_counts,
            "distribution_errors": errors,
        }
        _write_dataset(DESIGN_REPORT, metadata)
        print(json.dumps(matrix, indent=2))
        if errors:
            print("\n".join(errors), file=sys.stderr)
            return 1
        _write_dataset(DATASET_PATH, {"metadata": metadata, "issues": rows})
        print(f"Saved {len(rows)} rows to {DATASET_PATH}.")
    except (GitHubAPIError, KeyError, OSError, ValueError) as error:
        print(f"Dataset collection failed. {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
