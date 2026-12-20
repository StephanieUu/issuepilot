import json
from pathlib import Path
from unittest.mock import Mock

import pytest


def test_inventory_command_saves_all_pages(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, github_get: Mock, github_response
) -> None:
    from scripts.inventory_github_labels import main

    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    github_get.side_effect = [
        github_response({"private": False, "visibility": "public"}),
        github_response(
            [{"name": "Usage Question", "description": None}],
            Link='<https://api.github.com/repos/org/example/labels?page=2>; rel="next"',
        ),
        github_response([{"name": "BUG", "description": "Reports defects"}]),
    ]

    assert main(["org/example"]) == 0
    inventory = json.loads(
        Path("data/generated/v2/label_inventory.json").read_text(encoding="utf-8")
    )
    assert inventory["repositories"]["org/example"] == [
        {"name": "BUG", "description": "Reports defects"},
        {"name": "Usage Question", "description": None},
    ]
    assert github_get.call_args.kwargs["params"]["page"] == 2
    assert github_get.call_args.args[0].endswith("/repos/org/example/labels")


def test_targeted_issue_queries_preserve_exact_inventory_labels_for_mapping(
    github_get: Mock, github_response
) -> None:
    from issuepilot.github_client import fetch_issues

    github_get.side_effect = [
        github_response({"private": False, "visibility": "public"}),
        github_response(
            [
                {
                    "number": 1,
                    "title": "Reported by docs",
                    "body": None,
                    "state": "open",
                    "html_url": "https://github.com/org/example/issues/1",
                    "user": {"login": "docs"},
                    "labels": [
                        {"name": "type:docs"},
                        {"name": "type:bug"},
                        {"name": "docs user label"},
                    ],
                }
            ]
        ),
    ]

    (issue,) = fetch_issues(
        "org/example", None, label="type:bug", known_labels={"type:docs", "type:bug"}
    )

    assert issue.labels == ("type:docs", "type:bug", "[redacted] user label")
    assert issue.title == "Reported by [redacted]"
    assert github_get.call_args.kwargs["params"]["labels"] == "type:bug"
