from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator


class MonitorCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    url: HttpUrl
    check_interval_seconds: int = Field(default=60, ge=30, le=3600)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Name cannot be empty.")
        return cleaned


class MonitorUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    check_interval_seconds: int | None = Field(default=None, ge=30, le=3600)
    is_active: bool | None = None

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Name cannot be empty.")
        return cleaned


class MonitorRead(BaseModel):
    id: int
    name: str
    url: str
    check_interval_seconds: int
    is_active: bool
    current_status: Literal["UNKNOWN", "UP", "DOWN"]
    last_checked_at: datetime | None
    last_response_time_ms: float | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class MonitorCheckRead(BaseModel):
    id: int
    monitor_id: int
    status: Literal["UP", "DOWN"]
    status_code: int | None
    response_time_ms: float | None
    error_message: str | None
    checked_at: datetime

    model_config = ConfigDict(from_attributes=True)


class MonitorMetrics(BaseModel):
    total_monitors: int
    up_monitors: int
    down_monitors: int
    unknown_monitors: int
    checks_last_24_hours: int
    uptime_percentage_last_24_hours: float | None
    average_response_time_ms_last_24_hours: float | None
