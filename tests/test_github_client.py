from collections.abc import Callable
from unittest.mock import Mock

import pytest
import requests

from issuepilot.domain import GitHubIssue

REPO = "test-org/test.repo_1"
API_URL = f"https://api.github.com/repos/{REPO}"
PUBLIC = {"private": False, "visibility": "public"}


def issue(issue_number: int, **overrides: object) -> dict[str, object]:
    return {
        "number": issue_number,
        "title": "Unexpected behavior",
        "body": "Steps to reproduce",
        "labels": [{"name": "bug", "id": 123}],
        "state": "closed",
        "html_url": f"https://github.com/{REPO}/issues/{issue_number}",
        "user": {"login": "example-author", "email": "author@example.test"},
        "assignee": {"login": "example-assignee"},
        "comments": 3,
        **overrides,
    }


@pytest.mark.parametrize("value", [REPO, "Owner/.github", "o/r-a"])
def test_validate_repository_accepts_valid_slugs(value: str) -> None:
    from issuepilot.github_client import validate_repository

    assert validate_repository(value) == value


@pytest.mark.parametrize(
    "value",
    [
        "repo",
        "owner/",
        "/repo",
        "owner/repo/extra",
        "https://github.com/owner/repo",
        "owner/repo?x=1",
        "owner/..",
        "./repo",
        "owner/repo\n",
        "ow ner/repo",
        "a_b/repo",
    ],
)
def test_validate_repository_rejects_invalid_slugs(value: str) -> None:
    from issuepilot.github_client import InvalidRepositoryError, validate_repository

    with pytest.raises(InvalidRepositoryError, match="owner/repository"):
        validate_repository(value)


def test_fetch_paginates_and_keeps_only_issue_fields(
    github_get: Mock, github_response: Callable[..., requests.Response]
) -> None:
    from issuepilot.github_client import fetch_issues

    github_get.side_effect = [
        github_response(PUBLIC),
        github_response(
            [issue(1, body=None), {"pull_request": None}],
            Link='<https://api.github.com/repos/1/issues?page=2>; rel="next"',
        ),
        github_response(
            [issue(2)],
            Link='<https://api.github.com/repos/1/issues?page=1>; rel="prev"',
        ),
    ]

    with requests.Session() as session:
        issues = fetch_issues(REPO, "test-token", state="closed", session=session)

    assert issues == [
        GitHubIssue(
            1,
            REPO,
            "Unexpected behavior",
            "",
            ("bug",),
            "closed",
            f"https://github.com/{REPO}/issues/1",
        ),
        GitHubIssue(
            2,
            REPO,
            "Unexpected behavior",
            "Steps to reproduce",
            ("bug",),
            "closed",
            f"https://github.com/{REPO}/issues/2",
        ),
    ]
    metadata, *pages = github_get.call_args_list
    assert metadata.args == (API_URL,)
    for page_number, call in enumerate(pages, start=1):
        assert call.args == (f"{API_URL}/issues",)
        assert call.kwargs["params"] == {
            "state": "closed",
            "per_page": 100,
            "page": page_number,
        }
        assert call.kwargs["headers"]["Authorization"] == "Bearer test-token"
        assert call.kwargs["headers"]["Accept"] == "application/vnd.github+json"
        assert call.kwargs["timeout"] > 0
        assert call.kwargs["allow_redirects"] is False


def test_fetch_honours_page_limit_without_authentication(
    github_get: Mock, github_response: Callable[..., requests.Response]
) -> None:
    from issuepilot.github_client import fetch_issues

    github_get.side_effect = [
        github_response(PUBLIC),
        github_response(
            [issue(1)],
            Link='<https://api.github.com/repos/1/issues?page=2>; rel="next"',
        ),
    ]

    assert [item.number for item in fetch_issues(REPO, None, max_pages=1)] == [1]
    assert github_get.call_count == 2
    assert "Authorization" not in github_get.call_args.kwargs["headers"]


@pytest.mark.parametrize(
    ("options", "message"),
    [({"max_pages": 0}, "positive"), ({"state": "draft"}, "state")],
)
def test_fetch_rejects_invalid_options_before_making_requests(
    options: dict[str, object], message: str, github_get: Mock
) -> None:
    from issuepilot.github_client import fetch_issues

    with pytest.raises(ValueError, match=message):
        fetch_issues(REPO, None, **options)
    github_get.assert_not_called()


@pytest.mark.parametrize("visibility", ["private", "internal"])
def test_fetch_rejects_nonpublic_repositories_before_reading_issues(
    visibility: str, github_get: Mock, github_response: Callable[..., requests.Response]
) -> None:
    from issuepilot.github_client import NonPublicRepositoryError, fetch_issues

    github_get.side_effect = [
        github_response({"private": True, "visibility": visibility})
    ]

    with pytest.raises(NonPublicRepositoryError, match="public repository"):
        fetch_issues(REPO, "test-token")
    github_get.assert_called_once()


@pytest.mark.parametrize(
    ("status", "headers", "error_name", "message"),
    [
        (403, {"X-RateLimit-Remaining": "0"}, "GitHubRateLimitError", "rate limit"),
        (403, {"Retry-After": "60"}, "GitHubRateLimitError", "rate limit"),
        (403, {}, "GitHubAPIError", "access"),
        (404, {}, "RepositoryNotFoundError", "not found"),
        (429, {}, "GitHubRateLimitError", "rate limit"),
        (500, {}, "GitHubAPIError", "HTTP 500"),
        (301, {"Location": "https://example.test/other"}, "GitHubAPIError", "HTTP 301"),
    ],
)
def test_fetch_reports_http_failures_without_response_text(
    status: int,
    headers: dict[str, str],
    error_name: str,
    message: str,
    github_get: Mock,
    github_response: Callable[..., requests.Response],
) -> None:
    from issuepilot import github_client

    github_get.side_effect = [
        github_response(PUBLIC),
        github_response({"message": "secret payload"}, status, **headers),
    ]

    with pytest.raises(getattr(github_client, error_name), match=message) as error:
        github_client.fetch_issues(REPO, None)
    assert "secret payload" not in str(error.value)


@pytest.mark.parametrize(
    ("failure", "error_name", "message"),
    [
        (requests.Timeout, "GitHubTimeoutError", "timed out"),
        (requests.ConnectionError, "GitHubAPIError", "Could not reach"),
    ],
)
def test_fetch_reports_transport_errors(
    failure: type[requests.RequestException],
    error_name: str,
    message: str,
    github_get: Mock,
) -> None:
    from issuepilot import github_client

    github_get.side_effect = failure("secret payload")

    with pytest.raises(getattr(github_client, error_name), match=message) as error:
        github_client.fetch_issues(REPO, None)
    assert "secret payload" not in str(error.value)


@pytest.mark.parametrize(
    "payload", [None, {}, [5], [issue(1, labels=[{}])], [issue(1, number=True)]]
)
def test_fetch_rejects_malformed_issue_payloads(
    payload: object, github_get: Mock, github_response: Callable[..., requests.Response]
) -> None:
    from issuepilot.github_client import MalformedGitHubResponseError, fetch_issues

    github_get.side_effect = [github_response(PUBLIC), github_response(payload)]
    with pytest.raises(MalformedGitHubResponseError, match="issue data"):
        fetch_issues(REPO, None)


def test_fetch_rejects_invalid_json(
    github_get: Mock, github_response: Callable[..., requests.Response]
) -> None:
    from issuepilot.github_client import MalformedGitHubResponseError, fetch_issues

    invalid = github_response(None)
    invalid._content = b"not JSON"
    github_get.side_effect = [github_response(PUBLIC), invalid]

    with pytest.raises(MalformedGitHubResponseError, match="JSON"):
        fetch_issues(REPO, None)


def test_fetch_redacts_identifiers_and_tokens_from_retained_text(
    github_get: Mock, github_response: Callable[..., requests.Response]
) -> None:
    from issuepilot.github_client import fetch_issues

    github_get.side_effect = [
        github_response(PUBLIC),
        github_response(
            [
                issue(
                    1,
                    title="Ticket from example-author",
                    body=(
                        "Ask @example-maintainer or author@example.test. See https://github.com/example-profile. "
                        "Token test-private-value and ghp_exampleToken123."
                    ),
                    labels=[{"name": "bug"}, {"name": "@example-assignee"}],
                ),
            ]
        ),
    ]

    (result,) = fetch_issues(REPO, "test-private-value")

    assert result.title == "Ticket from [redacted]"
    assert result.body == (
        "Ask [redacted] or [redacted]. See https://github.com/[redacted]. "
        "Token [redacted] and [redacted]."
    )
    assert result.labels == ("bug", "[redacted]")


def test_author_redaction_keeps_target_label_meanings(
    github_get: Mock, github_response: Callable[..., requests.Response]
) -> None:
    from issuepilot.github_client import fetch_issues
    from issuepilot.labels import map_target_category

    github_get.side_effect = [
        github_response(PUBLIC),
        github_response(
            [
                issue(
                    1,
                    user={"login": "bug"},
                    labels=[{"name": "bug"}, {"name": "feature"}],
                )
            ]
        ),
    ]

    (result,) = fetch_issues(REPO, None)

    assert map_target_category(result.labels) is None
