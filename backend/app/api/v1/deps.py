"""Common API v1 query dependencies."""

from typing import Annotated

from fastapi import Depends, Query

from app.core.config import get_settings


class PaginationParams:
    """Validated pagination query parameters bounded by MAX_PAGE_SIZE (50)."""

    def __init__(
        self,
        page: int = Query(default=1, ge=1),
        page_size: int = Query(default=get_settings().default_page_size, ge=1, le=50),
    ) -> None:
        settings = get_settings()
        self.page = page
        self.page_size = min(page_size, settings.max_page_size)


PaginationDep = Annotated[PaginationParams, Depends()]
