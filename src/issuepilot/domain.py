"""Domain objects for issue triage."""

from dataclasses import dataclass


@dataclass(frozen=True)
class GitHubIssue:
    number: int
    repository: str
    title: str
    body: str
    labels: tuple[str, ...]
    state: str
    html_url: str
