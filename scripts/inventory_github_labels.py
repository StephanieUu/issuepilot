"""Record public GitHub repository label inventories for dataset design."""

import argparse
import sys
from datetime import UTC, datetime
from pathlib import Path

from issuepilot.config import load_settings
from issuepilot.github_client import (
    GitHubAPIError,
    fetch_label_inventory,
    validate_repository,
)
from scripts.fetch_training_data import _write_dataset

INVENTORY_PATH = Path("data/generated/v2/label_inventory.json")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repositories", nargs="+", type=validate_repository)
    args = parser.parse_args(argv)
    token = load_settings().github_token
    try:
        inventories = {
            repo: fetch_label_inventory(repo, token) for repo in args.repositories
        }
        _write_dataset(
            INVENTORY_PATH,
            {
                "retrieved_at": datetime.now(UTC).isoformat(),
                "repositories": inventories,
            },
        )
    except (GitHubAPIError, OSError) as error:
        print(f"Inventory failed. {error}", file=sys.stderr)
        return 1
    for repository, labels in inventories.items():
        print(f"{repository}: {len(labels)} labels")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
