"""Health check endpoint verifying MySQL 8 connectivity."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import get_db

router = APIRouter(tags=["health"])


@router.get("/health")
def health_check(db: Annotated[Session, Depends(get_db)]) -> dict[str, str]:
    db.execute(text("SELECT 1"))
    settings = get_settings()
    return {
        "status": "ok",
        "environment": settings.app_env,
        "database": "mysql",
    }
