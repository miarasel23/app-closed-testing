"""File storage abstraction supporting local disk and S3-compatible object storage."""

from pathlib import Path
import re
import uuid

import boto3

from app.core.config import settings

SAFE_FILENAME_RE = re.compile(r"[^a-zA-Z0-9._-]")


def sanitize_filename(filename: str) -> str:
    """Strip unsafe path characters from uploaded filenames."""
    base = Path(filename).name
    cleaned = SAFE_FILENAME_RE.sub("_", base)
    return cleaned or "upload.bin"


class StorageService:
    """Unified file storage for APKs, AABs, icons, and test screenshots."""

    def __init__(self) -> None:
        self.backend = settings.STORAGE_BACKEND.lower()

    def save_bytes(self, folder: str, filename: str, data: bytes) -> str:
        safe_name = f"{uuid.uuid4().hex}_{sanitize_filename(filename)}"
        key = f"{folder.strip('/')}/{safe_name}"

        if self.backend == "s3":
            client = self._s3_client()
            client.put_object(Bucket=settings.S3_BUCKET, Key=key, Body=data)
            return key

        target = (settings.storage_root / key).resolve()
        if not str(target).startswith(str(settings.storage_root)):
            raise ValueError("Invalid storage path.")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return key

    def get_local_path(self, key: str) -> Path:
        target = (settings.storage_root / key).resolve()
        if not str(target).startswith(str(settings.storage_root)):
            raise ValueError("Invalid storage key.")
        return target

    def read_bytes(self, key: str) -> bytes:
        if self.backend == "s3":
            client = self._s3_client()
            resp = client.get_object(Bucket=settings.S3_BUCKET, Key=key)
            return resp["Body"].read()
        return self.get_local_path(key).read_bytes()

    def _s3_client(self):
        kwargs = {"region_name": settings.S3_REGION}
        if settings.S3_ENDPOINT_URL:
            kwargs["endpoint_url"] = settings.S3_ENDPOINT_URL
        if settings.S3_ACCESS_KEY_ID and settings.S3_SECRET_ACCESS_KEY:
            kwargs["aws_access_key_id"] = settings.S3_ACCESS_KEY_ID
            kwargs["aws_secret_access_key"] = settings.S3_SECRET_ACCESS_KEY
        return boto3.client("s3", **kwargs)


storage_service = StorageService()
