from decimal import Decimal
from uuid import uuid4

from sqlalchemy import delete, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Experiment, Recommendation
from app.schemas import ExperimentResponse, StatsResponse


async def save_experiments(db: AsyncSession, experiments: list[dict[str, object]]) -> None:
    for metadata in experiments:
        data = ExperimentResponse.model_validate(metadata)
        model_version = data.model_version

        experiment = await db.scalar(
            select(Experiment).where(
                Experiment.model_name == data.model_name,
                Experiment.model_version == model_version,
            )
        )
        if experiment is None:
            experiment = Experiment(model_name=data.model_name, model_version=model_version)
            db.add(experiment)

        experiment.parameters = dict(data.parameters)
        experiment.ndcg_20 = data.metrics.get("NDCG@20")
        experiment.ndcg_50 = data.metrics.get("NDCG@50")
        experiment.ndcg_100 = data.metrics.get("NDCG@100")

    await db.commit()


def _experiment_to_response(experiment: Experiment) -> ExperimentResponse:
    metrics = {
        "NDCG@20": experiment.ndcg_20,
        "NDCG@50": experiment.ndcg_50,
        "NDCG@100": experiment.ndcg_100,
    }
    return ExperimentResponse.model_validate(
        {
            "model_name": experiment.model_name,
            "model_version": experiment.model_version,
            "parameters": experiment.parameters,
            "metrics": {name: value for name, value in metrics.items() if value is not None},
        }
    )


async def list_experiments(db: AsyncSession) -> list[ExperimentResponse]:
    result = await db.scalars(
        select(Experiment).order_by(
            Experiment.model_name,
            Experiment.model_version,
        )
    )
    return [_experiment_to_response(experiment) for experiment in result.all()]


async def get_experiment(
    db: AsyncSession,
    model_name: str,
    model_version: str = "v1",
) -> ExperimentResponse | None:
    experiment = await db.scalar(
        select(Experiment).where(
            Experiment.model_name == model_name,
            Experiment.model_version == model_version,
        )
    )

    if experiment is None:
        return None

    return _experiment_to_response(experiment)


async def save_prediction(
    db: AsyncSession,
    user_id: int,
    model_name: str,
    top_k: int,
    recommendations: list[str],
    inference_time_ms: float,
) -> list[Recommendation]:

    request_id = uuid4()
    res = []
    for position, item_id in enumerate(recommendations, start=1):
        row = Recommendation(
            request_id=request_id,
            user_id=Decimal(user_id),
            model_name=model_name,
            top_k=top_k,
            item_id=item_id,
            position=position,
            inference_time_ms=inference_time_ms,
        )
        db.add(row)
        res.append(row)

    await db.commit()

    return res


async def update_response_time(
    db: AsyncSession,
    rows: list[Recommendation],
    response_time_ms: float,
) -> None:
    for row in rows:
        row.response_time_ms = response_time_ms
    await db.commit()


async def get_history(
    db: AsyncSession,
    user_id: int | None = None,
    model_name: str | None = None,
    limit: int = 10,
    offset: int = 0,
) -> tuple[list[Recommendation], int]:

    filters = []
    if user_id is not None:
        filters.append(Recommendation.user_id == Decimal(user_id))
    if model_name is not None:
        filters.append(Recommendation.model_name == model_name)

    cnt_all = await db.scalar(select(func.count(Recommendation.id)).where(*filters))
    recommend = await db.scalars(
        select(Recommendation)
        .where(*filters)
        .order_by(
            Recommendation.created_at.desc(),
            Recommendation.request_id,
            Recommendation.position,
        )
        .limit(limit)
        .offset(offset),
    )

    return list(recommend.all()), cnt_all or 0


async def delete_history(
    db: AsyncSession,
    user_id: int | None,
) -> None:

    query = delete(Recommendation)
    if user_id is not None:
        query = query.where(Recommendation.user_id == Decimal(user_id))

    await db.execute(query)
    await db.commit()


async def get_stats(
    db: AsyncSession,
    model_name: str | None = None,
) -> StatsResponse:

    query = text("""
        SELECT
            COUNT(DISTINCT request_id) AS total_requests,
            COUNT(DISTINCT user_id) AS unique_users,
            COUNT(*) AS total_recommendations,
            COUNT(DISTINCT item_id) AS unique_items,
            AVG(inference_time_ms) FILTER (WHERE position = 1) AS avg_inference_ms,
            PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY inference_time_ms)
                FILTER (WHERE position = 1) AS p50_inference_ms,
            PERCENTILE_CONT(0.9) WITHIN GROUP (ORDER BY inference_time_ms)
                FILTER (WHERE position = 1) AS p90_inference_ms,
            AVG(response_time_ms) FILTER (WHERE position = 1) AS avg_response_ms,
            PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY response_time_ms)
                FILTER (WHERE position = 1) AS p50_response_ms,
            PERCENTILE_CONT(0.9) WITHIN GROUP (ORDER BY response_time_ms)
                FILTER (WHERE position = 1) AS p90_response_ms
        FROM recommendations
        WHERE model_name = :model_name OR :model_name IS NULL
    """)

    res = await db.execute(query, {"model_name": model_name})

    return StatsResponse.model_validate(res.mappings().one())
