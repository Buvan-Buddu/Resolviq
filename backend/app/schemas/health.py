from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class DependencyStatus(BaseModel):
    database: Literal["connected", "unavailable"]
    redis: Literal["connected", "unavailable"]


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    service: str
    version: str
    environment: str
    timestamp: datetime
    dependencies: DependencyStatus
