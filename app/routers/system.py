from fastapi import APIRouter

from app.config import settings
from app.schemas import HealthResponse, InfoResponse

router = APIRouter(tags=["System"])


@router.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    return HealthResponse(status="ok")


@router.get("/info", response_model=InfoResponse)
async def service_info() -> InfoResponse:
    return InfoResponse(
        app_name=settings.APP_NAME,
        version=settings.APP_VERSION,
        default_model_name=settings.DEFAULT_MODEL_NAME,
    )
