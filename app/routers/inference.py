from time import perf_counter
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user, require_role
from app.db import repository
from app.db.session import get_session
from app.schemas import (
    DeleteResponse,
    ForwardRequest,
    ForwardResponse,
    HistoryItem,
    HistoryListResponse,
    StatsResponse,
    TokenData,
)
from app.services.prediction import RecSysService

router = APIRouter(tags=["Inference"])


async def get_recsys_service(request: Request) -> RecSysService:
    service = getattr(request.app.state, "prediction_service", None)
    if not isinstance(service, RecSysService):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Recommendation service is not initialized",
        )
    return service


@router.post("/forward", response_model=ForwardResponse)
async def forward(
    payload: ForwardRequest,
    current_user: Annotated[TokenData, Depends(get_current_user)],
    service: Annotated[RecSysService, Depends(get_recsys_service)],
    db: Annotated[AsyncSession, Depends(get_session)],
) -> ForwardResponse:
    started = perf_counter()
    if payload.model_name not in service.available_models():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={
                "message": f"Unknown model: {payload.model_name}",
                "available_models": service.available_models(),
            },
        )
    inference_started = perf_counter()
    items = await service.predict(
        user_id=payload.user_id,
        top_k=payload.top_k,
        model_name=payload.model_name,
    )
    inference_time_ms = (perf_counter() - inference_started) * 1000
    response = ForwardResponse(
        user_id=payload.user_id,
        model_name=payload.model_name,
        recommendations=items,
    )
    rows = await repository.save_prediction(
        db,
        user_id=payload.user_id,
        model_name=payload.model_name,
        top_k=payload.top_k,
        recommendations=items,
        inference_time_ms=inference_time_ms,
    )
    response_time_ms = (perf_counter() - started) * 1000
    if rows:
        await repository.update_response_time(db, rows, response_time_ms)

    return response


@router.get("/history", response_model=HistoryListResponse)
async def get_history(
    current_user: Annotated[TokenData, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_session)],
    user_id: int | None = Query(default=None, gt=0),
    model_name: str | None = Query(default=None, min_length=1),
    limit: int = Query(default=10, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> HistoryListResponse:

    rows, total = await repository.get_history(
        db,
        user_id=user_id,
        model_name=model_name,
        limit=limit,
        offset=offset,
    )

    return HistoryListResponse(
        items=[HistoryItem.model_validate(row) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.delete("/history", response_model=DeleteResponse)
async def delete_history(
    admin_user: Annotated[TokenData, Depends(require_role("admin"))],
    db: Annotated[AsyncSession, Depends(get_session)],
    user_id: int | None = Query(default=None, gt=0),
) -> DeleteResponse:

    await repository.delete_history(db, user_id=user_id)

    target = f" for user_id={user_id}" if user_id is not None else ""

    return DeleteResponse(
        deleted=True,
        detail=f"History cleared{target} by {admin_user.sub}",
    )


@router.get("/stats", response_model=StatsResponse)
async def get_stats(
    current_user: Annotated[TokenData, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_session)],
    model_name: str | None = Query(default=None, min_length=1),
) -> StatsResponse:

    return await repository.get_stats(db, model_name=model_name)
