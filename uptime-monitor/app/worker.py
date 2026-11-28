import asyncio
import logging
import signal

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app.core.config import settings
from app.db import SessionLocal, engine
from app.services.checker import run_due_checks

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


async def main() -> None:
    scheduler = AsyncIOScheduler(timezone="UTC")
    scheduler.add_job(
        run_due_checks,
        trigger="interval",
        seconds=max(settings.worker_tick_seconds, 5),
        args=[SessionLocal],
        id="monitor-checks",
        max_instances=1,
        coalesce=True,
    )
    scheduler.start()
    logger.info("Monitoring worker started")

    stop_event = asyncio.Event()
    loop = asyncio.get_running_loop()
    for signal_name in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(signal_name, stop_event.set)

    try:
        await stop_event.wait()
    finally:
        scheduler.shutdown(wait=False)
        await engine.dispose()
        logger.info("Monitoring worker stopped")


if __name__ == "__main__":
    asyncio.run(main())
