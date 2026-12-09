"""Local change summaries from fixed categories and bounded aggregate metadata."""

from .exceptions import OperationalError

_SUBJECTS = {
    "docs": "docs: update project documentation",
    "tests": "test: update project tests",
    "build": "build: update build configuration",
    "source": "chore: update project source",
    "other": "chore: update staged files",
}


def validate_summary(files: int, categories: tuple[str, ...]) -> None:
    if type(files) is not int or not 0 <= files <= 2**31 - 1:
        raise OperationalError("Invalid advisory file count.")
    if (
        not isinstance(categories, tuple)
        or len(categories) > min(files, len(_SUBJECTS))
        or any(not isinstance(area, str) or area not in _SUBJECTS for area in categories)
        or len(set(categories)) != len(categories)
    ):
        raise OperationalError("Invalid advisory change categories.")


def draft(files: int, categories: tuple[str, ...]) -> str:
    """Draft a Conventional Commit within the precision supported by local metadata."""
    validate_summary(files, categories)
    if len(categories) == 1 and categories[0] != "other":
        return _SUBJECTS[categories[0]]
    noun = "file" if files == 1 else "files"
    return f"chore: update {files} staged {noun}"
