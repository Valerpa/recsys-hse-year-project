from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user
from app.db import repository
from app.db.session import get_session
from app.schemas import ExperimentResponse, TokenData

router = APIRouter(
    prefix="/experiments",
    tags=["Experiments"],
)


@router.get("", response_model=list[ExperimentResponse])
async def list_experiments(
    current_user: Annotated[TokenData, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_session)],
) -> list[ExperimentResponse]:
    return await repository.list_experiments(db)


@router.get("/{model_name}", response_model=ExperimentResponse)
async def get_experiment(
    model_name: str,
    current_user: Annotated[TokenData, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_session)],
    model_version: str = Query(default="v1", min_length=1),
) -> ExperimentResponse:
    experiment = await repository.get_experiment(
        db,
        model_name,
        model_version,
    )

    if experiment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Experiment not found: {model_name}/{model_version}",
        )

    return experiment
