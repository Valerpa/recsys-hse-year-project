from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status

from app.auth import get_current_user, require_role
from app.schemas import (
    DeleteResponse,
    ForwardRequest,
    ForwardResponse,
    HistoryItem,
    HistoryListResponse,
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
) -> ForwardResponse:
    if payload.model_name not in service.available_models():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={
                "message": f"Unknown model: {payload.model_name}",
                "available_models": service.available_models(),
            },
        )
    items = await service.predict(
        user_id=payload.user_id,
        top_k=payload.top_k,
        model_name=payload.model_name,
    )
    return ForwardResponse(
        user_id=payload.user_id,
        model_name=payload.model_name,
        recommendations=items,
    )


@router.get("/history", response_model=HistoryListResponse)
async def get_history(
    current_user: Annotated[TokenData, Depends(get_current_user)],
    user_id: int | None = Query(default=None, gt=0),
    model_name: str | None = Query(default=None, min_length=1),
    limit: int = Query(default=10, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> HistoryListResponse:
    mock_history = [
        HistoryItem(id=1, user_id=42, model_name="baseline-recsys-v1", item_id=101),
        HistoryItem(id=2, user_id=42, model_name="als-v2", item_id=205),
        HistoryItem(id=3, user_id=99, model_name="baseline-recsys-v1", item_id=309),
    ]
    filtered = [
        item
        for item in mock_history
        if (user_id is None or item.user_id == user_id)
        and (model_name is None or item.model_name == model_name)
    ]
    sliced = filtered[offset : offset + limit]
    return HistoryListResponse(
        items=sliced,
        total=len(filtered),
        limit=limit,
        offset=offset,
    )


@router.delete("/history", response_model=DeleteResponse)
async def delete_history(
    admin_user: Annotated[TokenData, Depends(require_role("admin"))],
    user_id: int | None = Query(default=None, gt=0),
) -> DeleteResponse:
    target = f" for user_id={user_id}" if user_id is not None else ""
    return DeleteResponse(
        deleted=True,
        detail=f"History cleared{target} by {admin_user.sub}",
    )
