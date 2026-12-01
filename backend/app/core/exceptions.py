"""Application HTTP-mappable exceptions."""

from fastapi import HTTPException, status


class AppError(HTTPException):
    """Base domain exception mapped to a clean HTTP error response."""

    def __init__(self, status_code: int, detail: str, code: str = "APP_ERROR") -> None:
        super().__init__(status_code=status_code, detail={"message": detail, "code": code})


class UnauthorizedError(AppError):
    def __init__(self, detail: str = "Authentication required") -> None:
        super().__init__(status.HTTP_401_UNAUTHORIZED, detail, "UNAUTHORIZED")


class ForbiddenError(AppError):
    def __init__(self, detail: str = "You do not have permission for this action") -> None:
        super().__init__(status.HTTP_403_FORBIDDEN, detail, "FORBIDDEN")


class NotFoundError(AppError):
    def __init__(self, detail: str = "Resource not found") -> None:
        super().__init__(status.HTTP_404_NOT_FOUND, detail, "NOT_FOUND")


class ConflictError(AppError):
    def __init__(self, detail: str = "Resource conflict") -> None:
        super().__init__(status.HTTP_409_CONFLICT, detail, "CONFLICT")


class BadRequestError(AppError):
    def __init__(self, detail: str = "Invalid request") -> None:
        super().__init__(status.HTTP_400_BAD_REQUEST, detail, "BAD_REQUEST")
