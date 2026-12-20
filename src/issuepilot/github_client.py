"""Read public issues through the GitHub REST API."""

import re
from collections.abc import Set as AbstractSet

import requests

from issuepilot.domain import GitHubIssue
from issuepilot.labels import map_target_category

_API_ROOT = "https://api.github.com"
_REPOSITORY = re.compile(r"[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*/[A-Za-z0-9._-]+")
_REDACTION = "[redacted]"
_IDENTIFIERS = re.compile(
    r"[\w.!#$%&'*+/=?^_`{|}~-]+@[\w-]+(?:\.[\w-]+)+"
    r"|(?<!\w)@[a-z0-9-]+(?:\[bot\])?"
    r"|(?<=github\.com/)[a-z0-9-]+"
    r"|\b(?:gh[pousr]_|github_pat_)[a-z0-9_]+",
    re.IGNORECASE,
)


class InvalidRepositoryError(ValueError):
    """The repository slug does not follow GitHub's naming rules."""


class GitHubAPIError(RuntimeError):
    """A GitHub request failed with a user-readable message."""


class GitHubRateLimitError(GitHubAPIError):
    """GitHub reported a rate limit."""


class RepositoryNotFoundError(GitHubAPIError):
    """The repository was not found or accessible."""


class NonPublicRepositoryError(GitHubAPIError):
    """The repository is outside the public import scope."""


class GitHubTimeoutError(GitHubAPIError):
    """GitHub did not respond within the client timeout."""


class MalformedGitHubResponseError(GitHubAPIError):
    """GitHub returned invalid JSON or an unexpected payload."""


def validate_repository(value: str) -> str:
    """Validate an owner/repository slug without accepting a URL."""
    owner, _, repository = value.partition("/")
    if not _REPOSITORY.fullmatch(value) or len(owner) > 39 or repository in {".", ".."}:
        raise InvalidRepositoryError(
            "Enter a GitHub repository in owner/repository format."
        )
    return value


def fetch_issues(
    repository: str,
    token: str | None,
    state: str = "all",
    max_pages: int = 5,
    *,
    session: requests.Session | None = None,
    label: str | None = None,
    known_labels: AbstractSet[str] = frozenset(),
) -> list[GitHubIssue]:
    """Read up to max_pages of issues from a public repository."""
    repository = validate_repository(repository)
    if state not in {"all", "open", "closed"}:
        raise ValueError("Issue state must be all, open, or closed.")
    if type(max_pages) is not int or max_pages < 1:
        raise ValueError("The page limit must be a positive integer.")

    allowed_labels = {name.strip().casefold() for name in known_labels}
    if session is not None:
        return _fetch_pages(
            session, repository, token, state, max_pages, label, allowed_labels
        )
    with requests.Session() as owned_session:
        return _fetch_pages(
            owned_session, repository, token, state, max_pages, label, allowed_labels
        )


def _fetch_pages(
    session: requests.Session,
    repository: str,
    token: str | None,
    state: str,
    max_pages: int,
    label: str | None,
    known_labels: AbstractSet[str],
) -> list[GitHubIssue]:
    repo_url, headers = _public_repository(session, repository, token)

    issues: dict[int, GitHubIssue] = {}
    params: dict[str, str | int] = {"state": state, "per_page": 100}
    if label is not None:
        params["labels"] = label
    for page in range(1, max_pages + 1):
        payload, has_next_page = _read_json(
            session,
            f"{repo_url}/issues",
            headers,
            params={**params, "page": page},
        )
        if not isinstance(payload, list):
            raise MalformedGitHubResponseError("GitHub returned invalid issue data.")
        for item in payload:
            if not isinstance(item, dict):
                raise MalformedGitHubResponseError(
                    "GitHub returned invalid issue data."
                )
            if "pull_request" not in item:
                issue = _parse_issue(item, repository, token, known_labels)
                issues.setdefault(issue.number, issue)
        if not has_next_page:
            break
    return list(issues.values())


def _public_repository(
    session: requests.Session, repository: str, token: str | None
) -> tuple[str, dict[str, str]]:
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2026-03-10",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"

    repo_url = f"{_API_ROOT}/repos/{repository}"
    metadata = _read_json(session, repo_url, headers)[0]
    if not isinstance(metadata, dict) or type(metadata.get("private")) is not bool:
        raise MalformedGitHubResponseError("GitHub returned invalid repository data.")
    if metadata["private"] or metadata.get("visibility") != "public":
        raise NonPublicRepositoryError("Choose a public repository on GitHub.")
    return repo_url, headers


def fetch_label_inventory(
    repository: str, token: str | None
) -> list[dict[str, str | None]]:
    """List the names and descriptions of all labels on a public repository."""
    repository = validate_repository(repository)
    labels: dict[str, str | None] = {}
    with requests.Session() as session:
        url, headers = _public_repository(session, repository, token)
        page = 1
        while True:
            payload, has_next = _read_json(
                session, f"{url}/labels", headers, {"per_page": 100, "page": page}
            )
            if not isinstance(payload, list):
                raise MalformedGitHubResponseError(
                    "GitHub returned invalid label data."
                )
            for entry in payload:
                if not isinstance(entry, dict) or not isinstance(
                    entry.get("name"), str
                ):
                    raise MalformedGitHubResponseError(
                        "GitHub returned invalid label data."
                    )
                description = entry.get("description")
                if description is not None and not isinstance(description, str):
                    raise MalformedGitHubResponseError(
                        "GitHub returned invalid label description."
                    )
                labels[entry["name"]] = description
            if not has_next:
                break
            page += 1
    return [
        {"name": name, "description": labels[name]}
        for name in sorted(labels, key=str.casefold)
    ]


def _read_json(
    session: requests.Session,
    url: str,
    headers: dict[str, str],
    params: dict[str, str | int] | None = None,
) -> tuple[object, bool]:
    try:
        response = session.get(
            url, headers=headers, params=params, timeout=15, allow_redirects=False
        )
    except requests.Timeout:
        raise GitHubTimeoutError("The GitHub request timed out. Try again.") from None
    except requests.RequestException:
        raise GitHubAPIError(
            "Could not reach GitHub. Check your connection and try again."
        ) from None

    status = response.status_code
    if status == 404:
        raise RepositoryNotFoundError(
            "The GitHub repository was not found or is inaccessible."
        )
    if status == 429 or (
        status == 403
        and (
            response.headers.get("X-RateLimit-Remaining") == "0"
            or "Retry-After" in response.headers
            or "secondary rate limit" in response.text.casefold()
        )
    ):
        raise GitHubRateLimitError(
            "GitHub's rate limit was reached. Wait before trying again."
        )
    if status in {401, 403}:
        raise GitHubAPIError(
            "GitHub denied access. Check the repository and optional token."
        )
    if status != 200:
        raise GitHubAPIError(
            f"GitHub returned HTTP {status}. Check the repository and try again."
        )

    try:
        # Use the link as a signal and send the next page request to the same API URL.
        return response.json(), "next" in response.links
    except ValueError:
        raise MalformedGitHubResponseError("GitHub returned invalid JSON.") from None


def _parse_issue(
    item: dict[str, object],
    repository: str,
    token: str | None,
    known_labels: AbstractSet[str],
) -> GitHubIssue:
    number = item.get("number")
    title = item.get("title")
    body = item.get("body")
    labels = item.get("labels")
    state = item.get("state")
    url = item.get("html_url")
    expected_url = f"https://github.com/{repository}/issues/{number}"
    if (
        type(number) is not int
        or number < 1
        or not isinstance(title, str)
        or (body is not None and not isinstance(body, str))
        or not isinstance(labels, list)
        or not isinstance(state, str)
        or state not in {"open", "closed"}
        or not isinstance(url, str)
        or url.casefold() != expected_url.casefold()
    ):
        raise MalformedGitHubResponseError("GitHub returned invalid issue data.")

    user = item.get("user")
    login = user.get("login") if isinstance(user, dict) else None
    author = (
        re.compile(rf"(?<![\w-]){re.escape(login)}(?![\w-])", re.IGNORECASE)
        if (isinstance(login, str) and login)
        else None
    )

    def redact(value: str) -> str:
        value = _IDENTIFIERS.sub(_REDACTION, value)
        if token:
            value = value.replace(token, _REDACTION)
        return author.sub(_REDACTION, value) if author else value

    names = []
    for label in labels:
        name = label.get("name") if isinstance(label, dict) else None
        if not isinstance(name, str):
            raise MalformedGitHubResponseError("GitHub returned invalid issue data.")
        # A known label can also be someone's login, such as "bug".
        names.append(
            name
            if name.strip().casefold() in known_labels or map_target_category((name,))
            else redact(name)
        )

    return GitHubIssue(
        number, repository, redact(title), redact(body or ""), tuple(names), state, url
    )
