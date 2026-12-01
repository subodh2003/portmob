"""Aggregate API v1 router."""

from fastapi import APIRouter

from app.api.v1 import (
    admin,
    auth,
    driver,
    health,
    kyc,
    notifications,
    organizations,
    provider,
    subscriptions,
)

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(driver.router)
api_router.include_router(provider.router)
api_router.include_router(organizations.router)
api_router.include_router(kyc.router)
api_router.include_router(subscriptions.router)
api_router.include_router(notifications.router)
api_router.include_router(admin.router)
