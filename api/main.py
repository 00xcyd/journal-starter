import logging
import os
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from api.config import get_settings
from api.logging_config import configure_logging
from api.repositories.postgres_repository import PostgresDB
from api.routers.journal_router import router as journal_router
from api.telemetry import configure_telemetry, instrument_app

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
    configure_logging()
    configure_telemetry()
    settings = get_settings()
    async with PostgresDB(settings.database_url) as database:
        app.state.database = database
        logger.info("Journal API ready; database connection established.")
        try:
            yield
        finally:
            logger.info("Journal API shutting down.")
            del app.state.database


app = FastAPI(
    title="Journal API",
    description="A simple journal API for tracking daily work, struggles, and intentions",
    lifespan=lifespan,
)
app.include_router(journal_router)
instrument_app(app)


@app.api_route("/version", methods=["GET", "HEAD"])
async def version() -> dict[str, str]:
    """Return the commit the running image was built from."""
    return {"commit": os.getenv("GIT_SHA", "unknown")}
