import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from unittest.mock import AsyncMock, Mock

import pytest

from app.config import Settings
from app.storage import (
    REQUIRED_ARTIFACTS,
    create_s3_client,
    download_artifact,
    ensure_artifacts,
    get_missing_artifacts,
)


def test_empty_cache(tmp_path: Path) -> None:
    missing = get_missing_artifacts(tmp_path)
    assert missing == list(REQUIRED_ARTIFACTS)


def test_complete_cache(tmp_path: Path) -> None:
    for artifact in REQUIRED_ARTIFACTS:
        path = tmp_path / artifact
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"test")

    assert get_missing_artifacts(tmp_path) == []


def test_empty_artifact(tmp_path: Path) -> None:
    for artifact in REQUIRED_ARTIFACTS:
        path = tmp_path / artifact
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"test")

    artifact = REQUIRED_ARTIFACTS[0]
    (tmp_path / artifact).write_bytes(b"")

    assert get_missing_artifacts(tmp_path) == [artifact]


def test_download_artifact(tmp_path: Path) -> None:
    client = AsyncMock()
    content = b"test artifact content"

    async def fake_download(Bucket: str, Key: str, Filename: str) -> None:
        Path(Filename).write_bytes(content)

    client.download_file.side_effect = fake_download
    local_path = tmp_path / "model" / "artifact.npy"
    asyncio.run(
        download_artifact(
            client=client,
            bucket_name="test-bucket",
            object_key="artifacts/model/artifact.npy",
            local_path=local_path,
        )
    )

    assert local_path.is_file()
    assert local_path.read_bytes() == content
    assert list(tmp_path.rglob("*part")) == []

    client.download_file.assert_awaited_once()


def test_failed_download(tmp_path: Path) -> None:
    client = AsyncMock()

    async def fake_download(
        Bucket: str,
        Key: str,
        Filename: str,
    ) -> None:
        Path(Filename).write_bytes(b"partial content")
        raise ConnectionError("Connection lost")

    client.download_file.side_effect = fake_download
    local_path = tmp_path / "artifact.npy"
    with pytest.raises(ConnectionError, match="Connection lost"):
        asyncio.run(
            download_artifact(
                client=client,
                bucket_name="test-bucket",
                object_key="artifacts/artifact.npy",
                local_path=local_path,
            )
        )

    assert not local_path.exists()
    assert list(tmp_path.rglob("*.part")) == []


def test_download_empty_artifact(tmp_path: Path) -> None:
    client = AsyncMock()
    local_path = tmp_path / "artifact.npy"

    with pytest.raises(ValueError, match="empty"):
        asyncio.run(
            download_artifact(
                client=client,
                bucket_name="test-bucket",
                object_key="artifacts/artifact.npy",
                local_path=local_path,
            )
        )

    assert not local_path.exists()
    assert list(tmp_path.rglob("*.part")) == []


def test_ensure_artifacts_complete_cache(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for artifact in REQUIRED_ARTIFACTS:
        path = tmp_path / artifact
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"test")

    mock_client = Mock(side_effect=AssertionError("Unexpected S3 connection"))
    monkeypatch.setattr(
        "app.storage.create_s3_client",
        mock_client,
    )
    asyncio.run(ensure_artifacts(tmp_path))
    mock_client.assert_not_called()


def test_ensure_artifacts_partial_cache(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    missing = list(REQUIRED_ARTIFACTS[:3])
    for artifact in REQUIRED_ARTIFACTS[3:]:
        path = tmp_path / artifact
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"existing content")
    client = AsyncMock()

    async def fake_download(
        Bucket: str,
        Key: str,
        Filename: str,
    ) -> None:
        Path(Filename).write_bytes(b"downloaded content")

    client.download_file.side_effect = fake_download

    @asynccontextmanager
    async def fake_create_client(config: Settings) -> AsyncIterator[AsyncMock]:
        yield client

    monkeypatch.setattr(
        "app.storage.create_s3_client",
        fake_create_client,
    )
    config = Settings(
        _env_file=None,
        S3_BUCKET_NAME="test-bucket",
        S3_PREFIX="artifacts",
        SECRET_KEY="test-secret-key-for-unit-tests-only-123456",
        CUSTOMER_PASSWORD="test-password",
        S3_ENDPOINT_URL=None,
    )
    asyncio.run(ensure_artifacts(tmp_path, config))

    assert get_missing_artifacts(tmp_path) == []
    assert client.download_file.await_count == 3

    downloaded_keys = [call.kwargs["Key"] for call in client.download_file.await_args_list]

    assert downloaded_keys == [f"artifacts/{artifact}" for artifact in missing]

    for artifact in REQUIRED_ARTIFACTS[3:]:
        assert (tmp_path / artifact).read_bytes() == b"existing content"


def test_ensure_artifacts_missing_bucket(
    tmp_path: Path,
) -> None:
    config = Settings(
        _env_file=None,
        SECRET_KEY="test-secret-key-for-unit-tests-only-123456",
        CUSTOMER_PASSWORD="test-password",
        S3_ENDPOINT_URL=None,
    )
    with pytest.raises(ValueError, match="S3_BUCKET_NAME"):
        asyncio.run(ensure_artifacts(tmp_path, config))


def test_missing_s3_endpoint() -> None:
    config = Settings(
        _env_file=None,
        SECRET_KEY="test-secret-key-for-unit-tests-only-123456",
        CUSTOMER_PASSWORD="test-password",
        S3_ENDPOINT_URL=None,
    )

    async def run() -> None:
        async with create_s3_client(config):
            pytest.fail("S3 client must not be created")

    with pytest.raises(ValueError, match="S3_ENDPOINT_URL"):
        asyncio.run(run())
