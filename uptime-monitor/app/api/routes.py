from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import case, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.models import Monitor, MonitorCheck
from app.schemas import (
    MonitorCheckRead,
    MonitorCreate,
    MonitorMetrics,
    MonitorRead,
    MonitorUpdate,
)

router = APIRouter(prefix="/api")


@router.get("/monitors", response_model=list[MonitorRead])
async def list_monitors(db: AsyncSession = Depends(get_db)) -> list[Monitor]:
    result = await db.scalars(select(Monitor).order_by(Monitor.created_at.desc()))
    return list(result.all())


@router.post("/monitors", response_model=MonitorRead, status_code=status.HTTP_201_CREATED)
async def create_monitor(
    payload: MonitorCreate,
    db: AsyncSession = Depends(get_db),
) -> Monitor:
    monitor = Monitor(
        name=payload.name,
        url=str(payload.url),
        check_interval_seconds=payload.check_interval_seconds,
    )
    db.add(monitor)
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A monitor with this URL already exists.",
        ) from exc
    await db.refresh(monitor)
    return monitor


@router.get("/monitors/{monitor_id}", response_model=MonitorRead)
async def get_monitor(
    monitor_id: int,
    db: AsyncSession = Depends(get_db),
) -> Monitor:
    monitor = await db.get(Monitor, monitor_id)
    if monitor is None:
        raise HTTPException(status_code=404, detail="Monitor not found.")
    return monitor


@router.patch("/monitors/{monitor_id}", response_model=MonitorRead)
async def update_monitor(
    monitor_id: int,
    payload: MonitorUpdate,
    db: AsyncSession = Depends(get_db),
) -> Monitor:
    monitor = await db.get(Monitor, monitor_id)
    if monitor is None:
        raise HTTPException(status_code=404, detail="Monitor not found.")

    for field, value in payload.model_dump(exclude_unset=True, exclude_none=True).items():
        setattr(monitor, field, value)

    await db.commit()
    await db.refresh(monitor)
    return monitor


@router.delete("/monitors/{monitor_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_monitor(
    monitor_id: int,
    db: AsyncSession = Depends(get_db),
) -> Response:
    monitor = await db.get(Monitor, monitor_id)
    if monitor is None:
        raise HTTPException(status_code=404, detail="Monitor not found.")
    await db.delete(monitor)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/monitors/{monitor_id}/checks", response_model=list[MonitorCheckRead])
async def get_monitor_checks(
    monitor_id: int,
    limit: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
) -> list[MonitorCheck]:
    monitor = await db.get(Monitor, monitor_id)
    if monitor is None:
        raise HTTPException(status_code=404, detail="Monitor not found.")

    result = await db.scalars(
        select(MonitorCheck)
        .where(MonitorCheck.monitor_id == monitor_id)
        .order_by(MonitorCheck.checked_at.desc())
        .limit(limit)
    )
    return list(result.all())


@router.get("/metrics", response_model=MonitorMetrics)
async def get_metrics(db: AsyncSession = Depends(get_db)) -> MonitorMetrics:
    monitors = await db.execute(
        select(Monitor.current_status, func.count(Monitor.id)).group_by(Monitor.current_status)
    )
    status_counts = {row[0]: row[1] for row in monitors.all()}

    since = datetime.now(timezone.utc) - timedelta(hours=24)
    checks = await db.execute(
        select(
            func.count(MonitorCheck.id),
            func.sum(case((MonitorCheck.status == "UP", 1), else_=0)),
            func.avg(MonitorCheck.response_time_ms),
        ).where(MonitorCheck.checked_at >= since)
    )
    total_checks, up_checks, average_response_time = checks.one()
    total_checks = total_checks or 0

    uptime = None
    if total_checks:
        uptime = round((up_checks or 0) * 100 / total_checks, 2)

    average_ms = round(average_response_time, 2) if average_response_time is not None else None

    return MonitorMetrics(
        total_monitors=sum(status_counts.values()),
        up_monitors=status_counts.get("UP", 0),
        down_monitors=status_counts.get("DOWN", 0),
        unknown_monitors=status_counts.get("UNKNOWN", 0),
        checks_last_24_hours=total_checks,
        uptime_percentage_last_24_hours=uptime,
        average_response_time_ms_last_24_hours=average_ms,
    )
