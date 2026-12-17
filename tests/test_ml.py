import asyncio
import json
from math import log2
from pathlib import Path

import numpy as np
import polars as pl
import pytest
from scipy.sparse import csr_matrix, save_npz

from app.ml.inference import RecSysModel
from app.ml.loader import load_models, load_top_popular
from app.ml.metrics import ndcg_at_k
from app.services.prediction import RecSysService
from app.services.experiments import ExperimentService


@pytest.fixture
def artifacts_dir(tmp_path: Path) -> Path:
    top_dir = tmp_path / "top_popular" / "v1"
    svd_dir = tmp_path / "svd" / "v1"
    elsa_dir = tmp_path / "elsa" / "v1"
    for directory in (top_dir, svd_dir, elsa_dir):
        directory.mkdir(parents=True)

    pl.DataFrame({
        "item_id": ["item_c", "item_a", "item_b"],
        "score": [100, 50, 20]
    }).write_parquet(top_dir / "model.parquet")
    user_mapping = pl.DataFrame({
        "user_id": [10, 20],
        "user_idx": [0, 1]
    })
    item_mapping = pl.DataFrame({
        "item_id": ["item_a", "item_b", "item_c"],
        "item_idx": [0, 1, 2]
    })
    for directory in (svd_dir, elsa_dir):
        user_mapping.write_parquet(directory / "user_mapping.parquet")
        item_mapping.write_parquet(directory / "item_mapping.parquet")
    np.save(
        svd_dir / "user_factors.npy",
        np.array([
            [1, 0],
            [0, 1]
        ], dtype=np.float32)
    )
    np.save(
        svd_dir / "item_factors.npy",
        np.array([
            [1, 0],
            [3, 0],
            [9, 0]
        ], dtype=np.float32)
    )
    np.save(
        svd_dir / "active_users.npy",
        np.array([True, False],
                 dtype=np.bool_
        ),

    )
    np.save(
        svd_dir / "active_items.npy",
        np.array(
            [True, True, False],
            dtype=np.bool_
        ),
    )
    np.save(
        elsa_dir / "item_embeddings.npy",
        np.array([
            [1, 0],
            [1, 0],
            [0, 1],
        ], dtype=np.float32),
    )
    np.save(
        elsa_dir / "item_popularity.npy",
        np.zeros(3, dtype=np.float64),
    )
    history = csr_matrix([
        [1, 0, 0],
        [0, 0, 0],
    ], dtype=np.float32)
    save_npz(elsa_dir / "user_history.npz", history)

    parameters = {
        "top_popular": {"top_k": 3},
        "svd": {"n_components": 2},
        "elsa": {
            "rank": 2,
            "beta": 3.0,
            "eps": 1e-6,
        },
    }
    for model_name, params in parameters.items():
        metadata = {
            "model_name": model_name,
            "model_version": "v1",
            "parameters": params,
            "metrics": {"NDCG@20": 0.1},
        }
        path = tmp_path / model_name / "v1" / "metadata.json"
        path.write_text(json.dumps(metadata), encoding="utf-8")
    return tmp_path


@pytest.fixture
def models(artifacts_dir: Path) -> dict[str, RecSysModel]:
    return load_models(artifacts_dir)


def test_top_popular(models: dict[str, RecSysModel]) -> None:
    model = models["top_popular"]
    assert model.predict(10, 2) == [
        "item_c",
        "item_a",
    ]
    assert model.predict(10, 2) == model.predict(20, 2)


def test_top_popular_large_k(models: dict[str, RecSysModel]) -> None:
    model = models["top_popular"]
    assert len(model.predict(10, 100)) == 3


def test_svd_prediction(models: dict[str, RecSysModel]) -> None:
    assert models["svd"].predict(10, 2) == [
        "item_b",
        "item_a",
    ]


def test_svd_inactive_items(models: dict[str, RecSysModel],) -> None:
    recommendations = models["svd"].predict(10, 3)
    assert "item_c" not in recommendations
    assert len(recommendations) == 2


def test_elsa_prediction(models: dict[str, RecSysModel]) -> None:
    assert models["elsa"].predict(10, 1) == [
        "item_b",
    ]


@pytest.mark.parametrize(
    "model_name",
    ["svd", "elsa"],
)
@pytest.mark.parametrize(
    "user_id",
    [20, 999],
)
def test_cold_start_fallback(
    models: dict[str, RecSysModel],
    model_name: str,
    user_id: int,
) -> None:
    expected = models["top_popular"].predict(user_id, 2)
    assert models[model_name].predict(user_id, 2) == expected


@pytest.mark.parametrize(
    "model_name",
    ["top_popular", "svd", "elsa"],
)
@pytest.mark.parametrize("top_k", [0, -1])
def test_invalid_top_k(
    models: dict[str, RecSysModel],
    model_name: str,
    top_k: int,
) -> None:
    with pytest.raises(ValueError):
        models[model_name].predict(10, top_k)


def test_missing_artifact(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        load_top_popular(tmp_path)


def test_ndcg_perfect_ranking() -> None:
    assert ndcg_at_k(
        ["item_a", "item_b"],
        {"item_a", "item_b"},
        2,
    ) == pytest.approx(1.0)


def test_ndcg_second_position() -> None:
    assert ndcg_at_k(
        ["item_a", "item_b"],
        {"item_b"},
        2,
    ) == pytest.approx(1 / log2(3))


def test_ndcg_no_hits() -> None:
    assert ndcg_at_k(
        ["item_a", "item_b"],
        {"item_c"},
        2,
    ) == 0.0


def test_prediction_service(
    models: dict[str, RecSysModel],
) -> None:
    service = RecSysService(models)
    assert set(service.available_models()) == {
        "top_popular",
        "svd",
        "elsa",
    }
    result = asyncio.run(service.predict(10, 2, "svd"))
    assert result == ["item_b", "item_a"]


def test_unknown_model(
    models: dict[str, RecSysModel],
) -> None:
    service = RecSysService(models)
    with pytest.raises(ValueError, match="Unknown model"):
        asyncio.run(service.predict(10, 2, "unknown"))


def test_experiment_service(
    artifacts_dir: Path,
) -> None:
    service = ExperimentService(
        artifacts_dir,
        ["top_popular", "svd", "elsa"],
    )
    assert len(service.list_experiments()) == 3
    experiment = service.get_experiment("svd")
    assert experiment["parameters"] == {
        "n_components": 2,
    }
    assert experiment["metrics"] == {
        "NDCG@20": 0.1,
    }


def test_experiment_metadata_isolation(
    artifacts_dir: Path,
) -> None:
    service = ExperimentService(
        artifacts_dir,
        ["svd"],
    )
    experiment = service.get_experiment("svd")
    experiment["parameters"] = {}
    assert service.get_experiment("svd")["parameters"] == {
        "n_components": 2,
    }
