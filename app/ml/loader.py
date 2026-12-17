import json
from pathlib import Path

import numpy as np
import polars as pl
from scipy.sparse import load_npz

from .inference import (
    ELSAModel,
    RecSysModel,
    SVDModel,
    TopPopularModel
)


def load_top_popular(
        artifact_dir: Path
) -> TopPopularModel:
    model_path = artifact_dir / "model.parquet"
    if not model_path.is_file():
        raise FileNotFoundError(f"Model artifact not found: {model_path}")
    data = pl.read_parquet(model_path, columns=["item_id", "score"])
    if data.is_empty():
        raise ValueError("Model artifact is empty")
    if data["item_id"].null_count() > 0:
        raise ValueError("Model contains null item IDs")
    if data["score"].null_count() > 0:
        raise ValueError("Model contains null scores")
    if data["item_id"].n_unique() != data.height:
        raise ValueError("Model contains duplicate item IDs")

    data = data.sort(["score", "item_id"], descending=[True, False])
    item_ids = tuple(data["item_id"].to_list())
    return TopPopularModel(item_ids=item_ids)


def load_svd(
        artifact_dir: Path,
        fallback: TopPopularModel,
) -> SVDModel:
    user_factors = np.load(artifact_dir / "user_factors.npy", allow_pickle=False)
    item_factors = np.load(artifact_dir / "item_factors.npy", allow_pickle=False)
    active_users = np.load(artifact_dir / "active_users.npy", allow_pickle=False)
    active_items = np.load(artifact_dir / "active_items.npy", allow_pickle=False)

    user_mapping = pl.read_parquet(artifact_dir / "user_mapping.parquet").sort("user_idx")
    item_mapping = pl.read_parquet(artifact_dir / "item_mapping.parquet").sort("item_idx")

    if user_factors.shape != (user_mapping.height, 2):
        raise ValueError("Invalid user factors shape")
    if item_factors.shape != (item_mapping.height, 2):
        raise ValueError("Invalid item factors shape")
    if active_users.shape != (user_mapping.height,):
        raise ValueError(
            f"Invalid active users shape: "
            f"expected {(user_mapping.height,)}, "
            f"got {active_users.shape}"
        )
    if active_items.shape != (item_mapping.height,):
        raise ValueError(
            f"Invalid active items shape: "
            f"expected {(item_mapping.height,)}, "
            f"got {active_items.shape}"
        )
    if not np.array_equal(
            user_mapping["user_idx"].to_numpy(),
            np.arange(user_mapping.height),
    ):
        raise ValueError("Invalid user mapping")
    if not np.array_equal(
            item_mapping["item_idx"].to_numpy(),
            np.arange(item_mapping.height),
    ):
        raise ValueError("Invalid item mapping")
    if active_users.dtype != np.bool_:
        raise ValueError("Invalid active users dtype")
    if active_items.dtype != np.bool_:
        raise ValueError("Invalid active items dtype")

    user_to_idx = {
        user_id: idx
        for idx, user_id in enumerate(
            user_mapping["user_id"].to_list()
        )
    }
    item_ids = tuple(item_mapping["item_id"].to_list())

    return SVDModel(
        user_factors=user_factors,
        item_factors=item_factors,
        user_to_idx=user_to_idx,
        item_ids=item_ids,
        active_users=active_users,
        active_items=active_items,
        fallback=fallback
    )


def load_elsa(
        artifact_dir: Path,
        fallback: TopPopularModel,
) -> ELSAModel:
    item_embeddings = np.load(artifact_dir / "item_embeddings.npy", allow_pickle=False)
    item_popularity = np.load(artifact_dir / "item_popularity.npy", allow_pickle=False)

    user_history = load_npz(artifact_dir / "user_history.npz").tocsr()

    user_mapping = pl.read_parquet(artifact_dir / "user_mapping.parquet").sort("user_idx")
    item_mapping = pl.read_parquet(artifact_dir / "item_mapping.parquet").sort("item_idx")

    with (artifact_dir / "metadata.json").open(encoding="utf-8") as file:
        metadata = json.load(file)

    parameters = metadata["parameters"]
    rank = int(parameters["rank"])
    beta = float(parameters["beta"])
    eps = float(parameters["eps"])

    n_users = user_mapping.height
    n_items = item_mapping.height
    if item_embeddings.shape != (n_items, rank):
        raise ValueError("Invalid item embeddings shape")
    if item_popularity.shape != (n_items,):
        raise ValueError("Invalid item popularity shape")
    if user_history.shape != (n_users, n_items):
        raise ValueError("Invalid user history shape")
    if not np.array_equal(
            user_mapping["user_idx"].to_numpy(),
            np.arange(n_users),
    ):
        raise ValueError("Invalid user mapping")
    if not np.array_equal(
            item_mapping["item_idx"].to_numpy(),
            np.arange(n_items),
    ):
        raise ValueError("Invalid item mapping")
    if not np.isfinite(item_embeddings).all():
        raise ValueError("Invalid item embeddings")
    if not np.isfinite(item_popularity).all():
        raise ValueError("Invalid item popularity")

    user_to_idx = {
        user_id: idx
        for idx, user_id in enumerate(
            user_mapping["user_id"].to_list()
        )
    }
    item_ids = tuple(item_mapping["item_id"].to_list())
    return ELSAModel(
        item_embeddings=item_embeddings,
        item_popularity=item_popularity,
        user_history=user_history,
        user_to_idx=user_to_idx,
        item_ids=item_ids,
        fallback=fallback,
        beta=beta,
        eps=eps
    )


def load_models(
    artifacts_dir: Path,
) -> dict[str, RecSysModel]:
    top_popular = load_top_popular(artifacts_dir / "top_popular" / "v1")
    svd = load_svd(artifacts_dir / "svd" / "v1", fallback=top_popular)
    elsa = load_elsa(artifacts_dir / "elsa" / "v1", fallback=top_popular)

    return {
        "top_popular": top_popular,
        "svd": svd,
        "elsa": elsa,
    }
