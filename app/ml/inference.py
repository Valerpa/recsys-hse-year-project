from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from scipy.sparse import csr_matrix

from typing import TypeAlias


@dataclass(frozen=True)
class TopPopularModel:
    item_ids: tuple[str, ...]

    def predict(
        self,
        user_id: int,
        top_k: int
    ) -> list[str]:
        if top_k <= 0:
            raise ValueError("top_k must be positive")
        return list(self.item_ids[:top_k])


@dataclass(frozen=True)
class SVDModel:
    user_factors: NDArray[np.float32]
    item_factors: NDArray[np.float32]
    user_to_idx: dict[int, int]
    item_ids: tuple[str, ...]
    active_users: NDArray[np.bool_]
    active_items: NDArray[np.bool_]
    fallback: TopPopularModel

    def predict(
        self,
        user_id: int,
        top_k: int
    ) -> list[str]:
        if top_k <= 0:
            raise ValueError("top_k must be positive")
        user_idx = self.user_to_idx.get(user_id)
        if user_idx is None or not self.active_users[user_idx]:
            return self.fallback.predict(user_id, top_k)
        user_vector = self.user_factors[user_idx]
        scores = self.item_factors @ user_vector
        scores[~self.active_items] = -np.inf
        k = min(top_k, int(self.active_items.sum()))
        if k == 0:
            return self.fallback.predict(user_id, top_k)
        top_indices = np.argpartition(scores, -k)[-k:]
        top_indices = top_indices[np.argsort(-scores[top_indices])]
        return [self.item_ids[idx] for idx in top_indices]


@dataclass(frozen=True)
class ELSAModel:
    item_embeddings: NDArray[np.float32]
    item_popularity: NDArray[np.float64]
    user_history: csr_matrix
    user_to_idx: dict[int, int]
    item_ids: tuple[str, ...]
    fallback: TopPopularModel
    beta: float
    eps: float

    def predict(
        self,
        user_id: int,
        top_k: int
    ) -> list[str]:
        if top_k <= 0:
            raise ValueError("top_k must be positive")
        user_idx = self.user_to_idx.get(user_id)
        if user_idx is None:
            return self.fallback.predict(user_id, top_k)
        history = self.user_history.getrow(user_idx)
        if history.nnz == 0:
            return self.fallback.predict(user_idx, top_k)
        user_vector = (history @ self.item_embeddings).ravel()
        scores = self.item_embeddings @ user_vector
        scores -= history.toarray().ravel()
        scores = scores / max(float(np.abs(scores).max()), 1e-12)
        scores = scores + (self.beta + self.eps) * self.item_popularity
        k = min(top_k, len(self.item_ids))
        top_indices = np.argpartition(scores, -k)[-k:]
        top_indices = top_indices[np.argsort(-scores[top_indices])]
        return [
            self.item_ids[int(idx)]
            for idx in top_indices
        ]


RecSysModel: TypeAlias = TopPopularModel | SVDModel | ELSAModel
