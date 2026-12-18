from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status

from app.auth import get_current_user
from app.schemas import ExperimentResponse, TokenData
from app.services.experiments import ExperimentService

router = APIRouter(
    prefix="/experiments",
    tags=["Experiments"],
)


async def get_experiment_service(
    request: Request,
) -> ExperimentService:
    service = getattr(
        request.app.state,
        "experiment_service",
        None,
    )

    if not isinstance(service, ExperimentService):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Experiment service is not initialized",
        )

    return service


@router.get("", response_model=list[ExperimentResponse])
async def list_experiments(
    current_user: Annotated[TokenData, Depends(get_current_user)],
    service: Annotated[
        ExperimentService,
        Depends(get_experiment_service),
    ],
) -> list[ExperimentResponse]:
    return [
        ExperimentResponse.model_validate(experiment) for experiment in service.list_experiments()
    ]


@router.get("/{model_name}", response_model=ExperimentResponse)
async def get_experiment(
    model_name: str,
    current_user: Annotated[TokenData, Depends(get_current_user)],
    service: Annotated[
        ExperimentService,
        Depends(get_experiment_service),
    ],
) -> ExperimentResponse:
    try:
        experiment = service.get_experiment(model_name)
    except (ValueError, KeyError) as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Experiment not found: {model_name}",
        ) from exc

    return ExperimentResponse.model_validate(experiment)
