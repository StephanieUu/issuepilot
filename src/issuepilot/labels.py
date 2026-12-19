"""Map GitHub labels to IssuePilot's training categories."""

_CATEGORY_BY_LABEL = {
    "bug": "bug",
    "feature": "feature",
    "enhancement": "feature",
    "question": "question",
    "help": "question",
    "documentation": "documentation",
    "docs": "documentation",
}
TARGET_CATEGORIES = tuple(sorted(set(_CATEGORY_BY_LABEL.values())))


def matching_target_categories(labels: tuple[str, ...]) -> set[str]:
    """Return the distinct categories matched by the supplied labels."""
    normalised = {label.strip().casefold() for label in labels}
    return {
        _CATEGORY_BY_LABEL[label] for label in normalised & _CATEGORY_BY_LABEL.keys()
    }


def map_target_category(labels: tuple[str, ...]) -> str | None:
    """Return the single recognised category, if there is one."""
    categories = matching_target_categories(labels)
    return categories.pop() if len(categories) == 1 else None
