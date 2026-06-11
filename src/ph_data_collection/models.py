from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class SourceConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    type: str
    enabled: bool = True
    options: dict[str, Any] = Field(default_factory=dict)


class AppConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    database_path: str
    raw_dir: str
    user_agent: str
    sources: list[SourceConfig]


class FetchResult(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    content: bytes
    content_type: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class NormalizedRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    source_id: str
    external_id: str
    title: Optional[str] = None
    url: Optional[str] = None
    published_at: Optional[str] = None
    payload: dict[str, Any] = Field(default_factory=dict)


class DownloadAssetRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    video_external_id: str
    status: str
    file_path: Optional[str] = None
    quality: Optional[str] = None
    format_id: Optional[str] = None
    size_bytes: Optional[int] = None
    sha256: Optional[str] = None
    error: Optional[str] = None
