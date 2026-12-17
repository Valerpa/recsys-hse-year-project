import json
from copy import deepcopy
from pathlib import Path


class ExperimentService:
    def __init__(
        self,
        artifacts_dir: Path,
        model_names: list[str]
    ) -> None:
        self._experiments: dict[str, dict[str, object]] = {}
        for model_name in model_names:
            metadata_path = artifacts_dir / model_name / "v1" / "metadata.json"
            with metadata_path.open(encoding="utf-8") as file:
                metadata = json.load(file)
            if metadata["model_name"] != model_name:
                raise ValueError(f"Invalid matadata for model: {model_name}")
            if not isinstance(metadata.get("parameters"), dict):
                raise ValueError(f"Invalid parameters for model: {model_name}")
            metadata.setdefault("metrics", {})
            self._experiments[model_name] = metadata

    def get_experiment(
        self,
        model_name: str
    ) -> dict[str, object]:
        experiment = self._experiments.get(model_name)
        if experiment is None:
            raise ValueError(f"Unknown model: {model_name}")
        return deepcopy(experiment)

    def list_experiments(self) -> list[dict[str, object]]:
        return [
            self.get_experiment(model_name)
            for model_name in self._experiments
        ]
