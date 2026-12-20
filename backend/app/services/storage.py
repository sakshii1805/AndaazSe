from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional, Tuple

from app.config import get_settings

logger = logging.getLogger(__name__)


class StorageService:
    """Stores uploaded audio/video recordings in AWS S3 with graceful local disk fallback."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self.local_root = Path(self.settings.local_storage_dir).resolve()
        self.local_root.mkdir(parents=True, exist_ok=True)
        self._s3_client = None
        self.backend = "local"

        if self.settings.s3_configured:
            try:
                import boto3

                self._s3_client = boto3.client(
                    "s3",
                    aws_access_key_id=self.settings.aws_access_key_id,
                    aws_secret_access_key=self.settings.aws_secret_access_key,
                    region_name=self.settings.aws_region,
                )
                self.backend = "s3"
                logger.info("AWS S3 storage initialized for bucket %s", self.settings.aws_s3_bucket)
            except Exception as exc:
                logger.warning("Failed to initialize AWS S3, falling back to local storage: %s", exc)
                self.backend = "local"

    def save_upload(self, recording_id: str, filename: str, content_type: str, source_path: Path) -> Tuple[str, str, str]:
        """Persist a staged upload file.

        Returns (storage_backend, storage_key, media_url).
        """
        safe_name = Path(filename).name.replace(" ", "_")
        storage_key = f"recordings/{recording_id}/{safe_name}"

        if self.backend == "s3" and self._s3_client is not None:
            try:
                self._s3_client.upload_file(
                    str(source_path),
                    self.settings.aws_s3_bucket,
                    storage_key,
                    ExtraArgs={"ContentType": content_type},
                )
                # Keep a local processing copy for OpenCV / Whisper, serve via API redirect/presigned URL
                dest = self._local_path_for(storage_key)
                dest.parent.mkdir(parents=True, exist_ok=True)
                if source_path.resolve() != dest.resolve():
                    dest.write_bytes(source_path.read_bytes())
                url = f"/api/recordings/{recording_id}/media"
                return "s3", storage_key, url
            except Exception as exc:
                logger.warning("S3 upload failed, falling back to local storage: %s", exc)

        dest = self._local_path_for(storage_key)
        dest.parent.mkdir(parents=True, exist_ok=True)
        if source_path.resolve() != dest.resolve():
            source_path.replace(dest)
        return "local", storage_key, f"/api/recordings/{recording_id}/media"

    def get_local_path(self, storage_key: str) -> Optional[Path]:
        path = self._local_path_for(storage_key)
        if path.exists():
            return path
        if self.backend == "s3" and self._s3_client is not None:
            try:
                path.parent.mkdir(parents=True, exist_ok=True)
                self._s3_client.download_file(self.settings.aws_s3_bucket, storage_key, str(path))
                return path
            except Exception as exc:
                logger.warning("S3 download failed for %s: %s", storage_key, exc)
        return None

    def get_presigned_url(self, storage_key: str, expires_in: int = 3600) -> Optional[str]:
        if self.backend == "s3" and self._s3_client is not None:
            try:
                return self._s3_client.generate_presigned_url(
                    "get_object",
                    Params={"Bucket": self.settings.aws_s3_bucket, "Key": storage_key},
                    ExpiresIn=expires_in,
                )
            except Exception as exc:
                logger.warning("Could not generate presigned URL: %s", exc)
        return None

    def delete_object(self, storage_key: str) -> None:
        if self.backend == "s3" and self._s3_client is not None:
            try:
                self._s3_client.delete_object(Bucket=self.settings.aws_s3_bucket, Key=storage_key)
            except Exception as exc:
                logger.warning("S3 delete failed for %s: %s", storage_key, exc)
        path = self._local_path_for(storage_key)
        if path.exists():
            try:
                path.unlink()
            except OSError:
                pass

    def _local_path_for(self, storage_key: str) -> Path:
        candidate = (self.local_root / storage_key).resolve()
        if self.local_root not in candidate.parents and candidate != self.local_root:
            raise ValueError("Invalid storage key path")
        return candidate


_storage_service: Optional[StorageService] = None


def get_storage_service() -> StorageService:
    global _storage_service
    if _storage_service is None:
        _storage_service = StorageService()
    return _storage_service
