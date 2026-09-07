"""Sanitized foundation errors; underlying SDK errors never become API output."""


class FirestoreConfigurationError(RuntimeError):
    pass


class FirestoreUnavailableError(RuntimeError):
    pass


class RepositoryConflictError(RuntimeError):
    pass


class InvalidCursorError(ValueError):
    pass
