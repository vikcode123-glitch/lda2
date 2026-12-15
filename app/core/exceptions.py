class AppError(Exception):
    """Base application exception."""


class NotFoundError(AppError):
    """Requested resource does not exist."""


class PermissionDeniedError(AppError):
    """Operation is not permitted."""


class ConflictError(AppError):
    """Operation conflicts with existing data."""