import asyncio

from ..ml.inference import RecSysModel


class RecSysService:
    def __init__(
        self,
        models: dict[str, RecSysModel]
    ) -> None:
        self._models = models.copy()

    def available_models(self) -> list[str]:
        return list(self._models)

    async def predict(
        self,
        user_id: int,
        top_k: int,
        model_name: str
    ) -> list[str]:
        model = self._models.get(model_name)
        if model is None:
            raise ValueError(f"Unknown model: {model_name}")
        return await asyncio.to_thread(
            model.predict,
            user_id,
            top_k
        )