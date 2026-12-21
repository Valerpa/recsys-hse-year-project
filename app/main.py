import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import settings
from app.db import repository
from app.db.session import Session
from app.ml.loader import load_models
from app.routers import auth, experiments, inference, system
from app.services.experiments import ExperimentService
from app.services.prediction import RecSysService
from app.storage import ensure_artifacts

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    logger.info("Initializing ML services")
    await ensure_artifacts(settings.ARTIFACTS_DIR)
    models = await asyncio.to_thread(
        load_models,
        settings.ARTIFACTS_DIR,
    )
    prediction_service = RecSysService(models)
    experiment_service = ExperimentService(
        settings.ARTIFACTS_DIR,
        list(models),
    )
    async with Session() as db:
        await repository.save_experiments(db, experiment_service.list_experiments())

    app.state.prediction_service = prediction_service
    app.state.experiment_service = experiment_service
    logger.info("Loaded models: %s", list(models))
    try:
        yield
    finally:
        del app.state.prediction_service
        del app.state.experiment_service
        logger.info("ML services shut down")


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    lifespan=lifespan,
)

app.include_router(system.router)
app.include_router(auth.router)
app.include_router(inference.router)
app.include_router(experiments.router)

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host=settings.APP_HOST,
        port=settings.APP_PORT,
        reload=True,
    )
