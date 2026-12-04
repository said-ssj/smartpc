"""Aggregator router for API v1 endpoints."""

from fastapi import APIRouter

from app.api.v1.routers import (
    account,
    admin,
    advisor,
    catalog,
    configurator,
    health,
    saved_configurations,
)

api_v1_router = APIRouter()
api_v1_router.include_router(health.router)
api_v1_router.include_router(catalog.router)
api_v1_router.include_router(configurator.router)
api_v1_router.include_router(advisor.router)
api_v1_router.include_router(account.router)
api_v1_router.include_router(saved_configurations.router)
api_v1_router.include_router(admin.router)
