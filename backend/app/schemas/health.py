"""Schemas for root and health endpoints."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class RootResponse(BaseModel):
    """Basic metadata returned by GET /."""

    service: str = Field(description="Application name")
    version: str = Field(description="Backend version")
    environment: str = Field(description="Active runtime environment")
    status: Literal["online"] = "online"
    docs_url: str = "/docs"
    health_url: str = "/api/v1/health"


class SubsystemHealth(BaseModel):
    """Status summary for an individual backend subsystem."""

    configured: bool
    status: Literal["ready", "pending_configuration", "available", "unavailable"]
    detail: str


class HealthResponse(BaseModel):
    """Response model for GET /api/v1/health."""

    status: Literal["ok", "degraded"]
    service: str
    version: str
    environment: str
    timestamp: datetime
    subsystems: dict[str, SubsystemHealth]
