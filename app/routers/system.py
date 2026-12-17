from typing import Annotated

from fastapi import APIRouter, Depends

from app.config import settings
from app.routers.inference import get_recsys_service
from app.schemas import HealthResponse, InfoResponse
from app.services.prediction import RecSysService

router = APIRouter(tags=["System"])


@router.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    return HealthResponse(status="ok")


@router.get("/info", response_model=InfoResponse)
async def service_info(
    service: Annotated[RecSysService, Depends(get_recsys_service)],
) -> InfoResponse:
    return InfoResponse(
        app_name=settings.APP_NAME,
        version=settings.APP_VERSION,
        description=(
            "Сервис рекомендаций товаров для маркетплейса "
            "на основе моделей популярности и персонализации"
        ),
        default_model_name=settings.DEFAULT_MODEL_NAME,
        available_models=service.available_models(),
    )
