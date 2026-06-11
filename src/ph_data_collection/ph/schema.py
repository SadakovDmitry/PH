from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field


class PageSnapshot(BaseModel):
    model_config = ConfigDict(extra="forbid")

    url: str
    final_url: str
    html: str
    evaluated: dict[str, Any] = Field(default_factory=dict)


class PhPerson(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    url: Optional[str] = None
    avatar_url: Optional[str] = None


class PhMediaDefinition(BaseModel):
    model_config = ConfigDict(extra="forbid")

    quality: Optional[str] = None
    format: Optional[str] = None
    video_url: Optional[str] = None
    default_quality: Optional[bool] = None
    raw: dict[str, Any] = Field(default_factory=dict)


class PhRelatedVideo(BaseModel):
    model_config = ConfigDict(extra="forbid")

    viewkey: Optional[str] = None
    video_id: Optional[str] = None
    title: Optional[str] = None
    url: Optional[str] = None
    thumbnail_url: Optional[str] = None
    duration: Optional[str] = None


class PhProfile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    profile_url: str
    username: str
    display_name: Optional[str] = None
    avatar_url: Optional[str] = None
    cover_url: Optional[str] = None
    verified: Optional[bool] = None
    bio: Optional[str] = None
    links: list[dict[str, str]] = Field(default_factory=list)
    stats: dict[str, Any] = Field(default_factory=dict)


class PhVideoListItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    viewkey: str
    url: str
    title: Optional[str] = None
    video_id: Optional[str] = None
    thumbnail_url: Optional[str] = None
    preview_url: Optional[str] = None
    mediabook: Optional[str] = None
    trailer_url: Optional[str] = None
    duration: Optional[str] = None
    published_at: Optional[str] = None
    source_page_url: Optional[str] = None


class PhVideoDetail(PhVideoListItem):
    model_config = ConfigDict(extra="forbid")

    original_title: Optional[str] = None
    description: Optional[str] = None
    upload_date: Optional[str] = None
    author: Optional[PhPerson] = None
    actors: list[PhPerson] = Field(default_factory=list)
    categories: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    rating: Optional[float] = None
    votes_up: Optional[int] = None
    votes_down: Optional[int] = None
    total_votes: Optional[int] = None
    thumbnail_urls: list[str] = Field(default_factory=list)
    media_definitions: list[PhMediaDefinition] = Field(default_factory=list)
    related_videos: list[PhRelatedVideo] = Field(default_factory=list)
    extraction_errors: list[str] = Field(default_factory=list)


class PhDownloadResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    viewkey: str
    status: str
    file_path: Optional[str] = None
    quality: Optional[str] = None
    format_id: Optional[str] = None
    size_bytes: Optional[int] = None
    sha256: Optional[str] = None
    error: Optional[str] = None


class PhProfileResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    profile: PhProfile
    list_pages: list[str] = Field(default_factory=list)
    videos: list[PhVideoDetail] = Field(default_factory=list)
    download_results: list[PhDownloadResult] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)


class PhCollectionBundle(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_type: str = "ph_profile"
    profiles: list[PhProfileResult] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
