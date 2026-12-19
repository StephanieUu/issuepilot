"""Environment settings for IssuePilot."""

import os
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Settings:
    github_token: str | None = field(default=None, repr=False)


def load_settings() -> Settings:
    """Read settings from the current process environment."""
    return Settings(github_token=os.getenv("GITHUB_TOKEN"))
