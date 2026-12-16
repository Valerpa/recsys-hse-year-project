from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user, require_role
from app.db import repository
from app.db.session import get_session
from app.schemas import (
    DeleteResponse,
    ForwardRequest,
    ForwardResponse,
    HistoryListResponse,
    StatsResponse,
    TokenData,
)

router = APIRouter(tags=["Inference"])


async def get_recsys_service():
    class DummyRecSysService:
        async def predict(self, user_id: int, top_k: int, model_name: str) -> list[int]:
            base = sum(ord(ch) for ch in model_name) % 100
            return [base + i for i in range(1, top_k + 1)]

    return DummyRecSysService()


@router.post("/forward", response_model=ForwardResponse)
async def forward(
    payload: ForwardRequest,
    current_user: Annotated[TokenData, Depends(get_current_user)],
    service=Depends(get_recsys_service),
) -> ForwardResponse:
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
        items=rows,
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
