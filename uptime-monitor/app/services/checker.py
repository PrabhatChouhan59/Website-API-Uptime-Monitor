import asyncio
import logging
from dataclasses import dataclass
from datetime import datetime, timezone

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.core.config import settings
from app.models import Monitor, MonitorCheck
from app.services.notifications import send_status_alert

logger = logging.getLogger(__name__)


@dataclass
class CheckResult:
    status: str
    status_code: int | None
    response_time_ms: float | None
    error_message: str | None = None


async def fetch_status(client: httpx.AsyncClient, url: str) -> CheckResult:
    """Request one URL and return a small result object for the database layer."""
    started_at = asyncio.get_running_loop().time()

    try:
        response = await client.get(url)
        elapsed_ms = (asyncio.get_running_loop().time() - started_at) * 1000
        current_status = "UP" if response.status_code < 400 else "DOWN"
        return CheckResult(
            status=current_status,
            status_code=response.status_code,
            response_time_ms=round(elapsed_ms, 2),
        )
    except httpx.RequestError as exc:
        elapsed_ms = (asyncio.get_running_loop().time() - started_at) * 1000
        # Keep the message short so a long exception does not fill the check history.
        return CheckResult(
            status="DOWN",
            status_code=None,
            response_time_ms=round(elapsed_ms, 2),
            error_message=type(exc).__name__,
        )


async def check_monitor(
    monitor_id: int,
    session_factory: async_sessionmaker,
    client: httpx.AsyncClient,
) -> None:
    async with session_factory() as session:
        monitor = await session.get(Monitor, monitor_id)
        if monitor is None or not monitor.is_active:
            return
        url = monitor.url

    result = await fetch_status(client, url)
    checked_at = datetime.now(timezone.utc)

    async with session_factory() as session:
        monitor = await session.get(Monitor, monitor_id)
        if monitor is None:
            return

        old_status = monitor.current_status
        check = MonitorCheck(
            monitor_id=monitor_id,
            status=result.status,
            status_code=result.status_code,
            response_time_ms=result.response_time_ms,
            error_message=result.error_message,
            checked_at=checked_at,
        )
        session.add(check)
        monitor.current_status = result.status
        monitor.last_checked_at = checked_at
        monitor.last_response_time_ms = result.response_time_ms
        await session.commit()
        monitor_name = monitor.name

    # Do not alert on the first result; only notify when a known state changes.
    if old_status in {"UP", "DOWN"} and old_status != result.status:
        await send_status_alert(
            monitor_name=monitor_name,
            url=url,
            old_status=old_status,
            new_status=result.status,
        )


async def run_due_checks(session_factory: async_sessionmaker) -> None:
    now = datetime.now(timezone.utc)
    async with session_factory() as session:
        result = await session.execute(
            select(Monitor.id, Monitor.check_interval_seconds, Monitor.last_checked_at).where(
                Monitor.is_active.is_(True)
            )
        )
        rows = result.all()

    due_ids: list[int] = []
    for monitor_id, interval_seconds, last_checked_at in rows:
        if last_checked_at is None:
            due_ids.append(monitor_id)
        else:
            # Some SQLite test databases return naive timestamps; handle both forms.
            if last_checked_at.tzinfo is None:
                last_checked_at = last_checked_at.replace(tzinfo=timezone.utc)
            if (now - last_checked_at).total_seconds() >= interval_seconds:
                due_ids.append(monitor_id)

    if not due_ids:
        return

    semaphore = asyncio.Semaphore(settings.check_concurrency)
    timeout = httpx.Timeout(settings.request_timeout_seconds)
    async with httpx.AsyncClient(
        timeout=timeout,
        follow_redirects=True,
        headers={"User-Agent": "uptime-monitor/1.0"},
    ) as client:

        async def run_one(monitor_id: int) -> None:
            async with semaphore:
                try:
                    await check_monitor(monitor_id, session_factory, client)
                except Exception:
                    logger.exception("Could not save a health check for monitor %s", monitor_id)

        await asyncio.gather(*(run_one(monitor_id) for monitor_id in due_ids))
