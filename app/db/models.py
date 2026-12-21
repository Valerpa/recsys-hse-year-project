from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import JSON, BigInteger, DateTime, Numeric, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Recommendation(Base):
    __tablename__ = "recommendations"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    request_id: Mapped[UUID]
    user_id: Mapped[Decimal] = mapped_column(Numeric(20, 0))
    model_name: Mapped[str]
    top_k: Mapped[int]
    item_id: Mapped[str]
    position: Mapped[int]
    inference_time_ms: Mapped[float]
    response_time_ms: Mapped[float | None]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Experiment(Base):
    __tablename__ = "experiments"

    id: Mapped[int] = mapped_column(primary_key=True)
    model_name: Mapped[str]
    model_version: Mapped[str]
    parameters: Mapped[dict[str, object]] = mapped_column(JSON)
    ndcg_20: Mapped[float | None]
    ndcg_50: Mapped[float | None]
    ndcg_100: Mapped[float | None]
