import polars as pl


def ndcg_at_k(df: pl.DataFrame, k: int = 10) -> float:
    """Mean binary NDCG@K per user; skip users without relevant items.

    Input: user_id, item_id, target_like, score.
    Each user-item pair must be unique within the evaluated period.
    """
    return (
        df.with_columns(
            pl.col('target_like').sum().over('user_id').alias('n_relevant')
        )
        .filter(pl.col('n_relevant') > 0)
        .sort(['user_id', 'score', 'item_id'], descending=[False, True, False])
        .with_columns(pl.col('item_id').cum_count().over('user_id').alias('rank'))
        .filter(pl.col('rank') <= k)
        .with_columns(
            (pl.col('target_like') / (pl.col('rank') + 1).log(2)).alias('dcg'),
            ((pl.col('rank') <= pl.col('n_relevant')).cast(pl.Float64)
             / (pl.col('rank') + 1).log(2)).alias('idcg'),
        )
        .group_by('user_id')
        .agg(pl.col('dcg').sum(), pl.col('idcg').sum())
        .select((pl.col('dcg') / pl.col('idcg')).mean())
        .item()
    )
