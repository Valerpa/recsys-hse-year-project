from math import log2


def ndcg_at_k(
    recommendations: list[str],
    relevant_items: set[str],
    k: int
) -> float:
    if k <= 0:
        raise ValueError("k must be positive")
    if not relevant_items:
        raise ValueError("Relevant items must not be empty")
    dcg = sum(
        1.0 / log2(rank + 1)
        for rank, item_id in enumerate(
            recommendations[:k],
            start=1
        )
        if item_id in relevant_items
    )
    idcg = sum(
        1.0 / log2(rank + 1)
        for rank in range(
            1, min(k, len(relevant_items)) + 1
        )
    )
    return dcg / idcg
