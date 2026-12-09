"""Errors suitable for display at the CLI trust boundary."""


class OperationalError(Exception):
    """A requested operation could not complete. Messages must be content-free."""
