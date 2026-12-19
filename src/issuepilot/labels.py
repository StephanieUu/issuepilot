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


def map_target_category(labels: tuple[str, ...]) -> str | None:
    """Return the single recognised category, if there is one."""
    normalised = {label.strip().casefold() for label in labels}
    categories = {
        _CATEGORY_BY_LABEL[label] for label in normalised & _CATEGORY_BY_LABEL.keys()
    }
    return categories.pop() if len(categories) == 1 else None
