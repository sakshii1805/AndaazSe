from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Andaaz Se"
    environment: str = "development"
    host: str = "0.0.0.0"
    port: int = 8000
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"

    max_upload_size_mb: int = 250
    local_storage_dir: str = "./data/uploads"
    local_data_dir: str = "./data/store"
    frames_dir: str = "./data/frames"

    mongodb_uri: str = ""
    mongodb_db_name: str = "andaaz_se"

    aws_access_key_id: str = ""
    aws_secret_access_key: str = ""
    aws_region: str = "ap-south-1"
    aws_s3_bucket: str = ""

    openai_api_key: str = ""
    openai_whisper_model: str = "whisper-1"
    openai_llm_model: str = "gpt-4o-mini"

    max_keyframes: int = 12

    strands_enabled: bool = True
    strands_model_provider: str = "openai"
    bedrock_model_id: str = "anthropic.claude-3-5-sonnet-20241022-v2:0"

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def s3_configured(self) -> bool:
        return bool(self.aws_s3_bucket and self.aws_access_key_id and self.aws_secret_access_key)

    @property
    def mongo_configured(self) -> bool:
        return bool(self.mongodb_uri)

    @property
    def openai_configured(self) -> bool:
        return bool(self.openai_api_key)

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024

    def ensure_dirs(self) -> None:
        for path_str in (self.local_storage_dir, self.local_data_dir, self.frames_dir):
            Path(path_str).mkdir(parents=True, exist_ok=True)


@lru_cache()
def get_settings() -> Settings:
    settings = Settings()
    settings.ensure_dirs()
    return settings
