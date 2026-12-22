from __future__ import annotations

import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import TYPE_CHECKING

import aioboto3
import certifi
from aiobotocore.config import AioConfig

from app.config import Settings, settings

if TYPE_CHECKING:
    from types_aiobotocore_s3 import S3Client


logger = logging.getLogger(__name__)


REQUIRED_ARTIFACTS: tuple[str, ...] = (
    "top_popular/v1/model.parquet",
    "top_popular/v1/metadata.json",
    "svd/v1/user_factors.npy",
    "svd/v1/item_factors.npy",
    "svd/v1/user_mapping.parquet",
    "svd/v1/item_mapping.parquet",
    "svd/v1/active_users.npy",
    "svd/v1/active_items.npy",
    "svd/v1/metadata.json",
    "elsa/v1/item_embeddings.npy",
    "elsa/v1/item_popularity.npy",
    "elsa/v1/user_history.npz",
    "elsa/v1/user_mapping.parquet",
    "elsa/v1/item_mapping.parquet",
    "elsa/v1/metadata.json",
)


def get_missing_artifacts(artifacts_dir: Path) -> list[str]:
    missing = []
    for artifact in REQUIRED_ARTIFACTS:
        local_path = artifacts_dir / artifact
        if not local_path.is_file() or local_path.stat().st_size == 0:
            missing.append(artifact)
    return missing


@asynccontextmanager
async def create_s3_client(
    config: Settings,
) -> AsyncGenerator[S3Client]:
    if not config.S3_ENDPOINT_URL:
        raise ValueError("S3_ENDPOINT_URL is not configured")
    if not config.S3_REGION:
        raise ValueError("S3_REGION is not configured")
    if not config.S3_ACCESS_KEY_ID:
        raise ValueError("S3_ACCESS_KEY_ID is not configured")
    if (
        config.S3_SECRET_ACCESS_KEY is None
        or not config.S3_SECRET_ACCESS_KEY.get_secret_value().strip()
    ):
        raise ValueError("S3_SECRET_ACCESS_KEY is not configured")

    access_key = config.S3_ACCESS_KEY_ID
    secret_key = config.S3_SECRET_ACCESS_KEY.get_secret_value()
    if config.S3_TENANT_ID:
        access_key = f"{config.S3_TENANT_ID}:{access_key}"
    session = aioboto3.Session()
    async with session.client(
        "s3",
        endpoint_url=config.S3_ENDPOINT_URL,
        region_name=config.S3_REGION,
        aws_access_key_id=access_key,
        aws_secret_access_key=secret_key,
        verify=certifi.where(),
        config=AioConfig(
            signature_version="s3v4",
            s3={"addressing_style": "path"},
        ),
    ) as client:
        yield client


async def download_artifact(
    client: S3Client, bucket_name: str, object_key: str, local_path: Path
) -> None:
    local_path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(
        dir=local_path.parent, prefix=f"{local_path.name}", suffix=".part", delete=False
    ) as temp_file:
        temp_path = Path(temp_file.name)
    try:
        await client.download_file(Bucket=bucket_name, Key=object_key, Filename=str(temp_path))
        if temp_path.stat().st_size == 0:
            raise ValueError(f"Downloaded artifact is empty: {object_key}")
        temp_path.replace(local_path)
    finally:
        temp_path.unlink(missing_ok=True)


async def ensure_artifacts(artifact_dir: Path, config: Settings = settings) -> None:
    missing = get_missing_artifacts(artifact_dir)
    if not missing:
        logger.info("All models artifact are available locally")
        return
    bucket_name = config.S3_BUCKET_NAME
    if not bucket_name:
        raise ValueError("S3_BUCKET_NAME is not configured")
    prefix = config.S3_PREFIX.strip("/")
    logger.info("Downloading %d missing artifacts from S3", len(missing))

    async with create_s3_client(config) as client:
        for artifact in missing:
            object_key = f"{prefix}/{artifact}"
            local_path = artifact_dir / artifact
            logger.info("Downloading artifact: %s", object_key)

            await download_artifact(
                client=client, bucket_name=bucket_name, object_key=object_key, local_path=local_path
            )
    remaining = get_missing_artifacts(artifact_dir)
    if remaining:
        raise RuntimeError(f"Missing artifacts after download: {remaining}")
    logger.info("All models artifacts are ready")
