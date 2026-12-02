"""Standalone background worker process entrypoint (`python -m backend.app.worker`)."""

from __future__ import annotations

import signal
import time

from backend.app.core.config import get_settings
from backend.app.core.database import create_db_engine, create_session_factory
from backend.app.core.logging import configure_logging
from backend.app.models import Base
from backend.app.repositories.research_repository import ResearchRepository
from backend.app.services.worker import ResearchWorker


def main() -> None:
    """Run the standalone ResearchWorker until interrupted."""
    logger = configure_logging()
    settings = get_settings()
    engine = create_db_engine(settings.database_url)
    Base.metadata.create_all(bind=engine)
    session_factory = create_session_factory(engine)
    repo = ResearchRepository(session_factory)
    worker = ResearchWorker(repository=repo, settings=settings)

    stop = False

    def _handle_signal(_signum, _frame):
        nonlocal stop
        stop = True

    signal.signal(signal.SIGINT, _handle_signal)
    signal.signal(signal.SIGTERM, _handle_signal)

    worker.start()
    logger.info("Standalone research worker running.")
    try:
        while not stop:
            time.sleep(0.5)
    finally:
        worker.stop()
        engine.dispose()


if __name__ == "__main__":
    main()
