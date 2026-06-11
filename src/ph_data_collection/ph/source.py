from __future__ import annotations

import json
from typing import Any

from ..models import DownloadAssetRecord, FetchResult, NormalizedRecord, SourceConfig
from ..sources import DataSource
from .downloader import VideoDownloader
from .schema import PhCollectionBundle
from .scraper import PornhubScraper


class PornhubProfileSource(DataSource):
    def __init__(self, config: SourceConfig) -> None:
        super().__init__(config)
        self._validate_options()

    def fetch(self, client: Any) -> FetchResult:
        options = self.config.options
        scraper = PornhubScraper(
            user_agent=getattr(client, "user_agent", "PHDataCollector/0.1"),
            headless=bool(options.get("headless", True)),
            timeout_ms=int(options.get("timeout_ms", 30000)),
            wait_ms=int(options.get("wait_ms", 1500)),
            rate_limit_seconds=float(options.get("rate_limit_seconds", 2)),
            cookies_path=_optional_path(options.get("cookies_path")),
            browser_channel=_optional_path(options.get("browser_channel")),
            browser_executable_path=_optional_path(options.get("browser_executable_path")),
        )
        bundle = scraper.collect_profiles(
            profile_urls=_profile_urls(options),
            max_pages=int(options.get("max_pages", 3)),
            max_videos=int(options.get("max_videos", 100)),
            include_video_details=bool(options.get("include_video_details", True)),
            include_related=bool(options.get("include_related", True)),
            include_media_definitions=bool(options.get("include_media_definitions", True)),
        )
        if bool(options.get("download_enabled", False)):
            self._download_videos(bundle)
        content = json.dumps(bundle.model_dump(mode="json"), ensure_ascii=False, sort_keys=True, indent=2).encode("utf-8")
        return FetchResult(
            content=content,
            content_type="application/json",
            metadata={
                "source_type": "ph_profile",
                "profile_count": len(bundle.profiles),
                "video_count": sum(len(profile.videos) for profile in bundle.profiles),
                "download_count": sum(len(profile.download_results) for profile in bundle.profiles),
                "errors": bundle.errors,
            },
        )

    def extract_records(self, result: FetchResult) -> list[NormalizedRecord]:
        bundle = _bundle_from_result(result)
        records: list[NormalizedRecord] = []
        for profile_result in bundle.profiles:
            profile = profile_result.profile
            profile_external_id = f"profile:{profile.username}"
            records.append(
                NormalizedRecord(
                    source_id=self.config.id,
                    external_id=profile_external_id,
                    title=profile.display_name or profile.username,
                    url=profile.profile_url,
                    payload={
                        "record_type": "profile",
                        **profile.model_dump(mode="json"),
                    },
                )
            )
            downloads_by_viewkey = {
                download.viewkey: download.model_dump(mode="json")
                for download in profile_result.download_results
            }
            for video in profile_result.videos:
                records.append(
                    NormalizedRecord(
                        source_id=self.config.id,
                        external_id=f"video:{video.viewkey}",
                        title=video.title,
                        url=video.url,
                        published_at=video.upload_date or video.published_at,
                        payload={
                            "record_type": "video",
                            "profile_external_id": profile_external_id,
                            "profile_url": profile.profile_url,
                            "download": downloads_by_viewkey.get(video.viewkey),
                            **video.model_dump(mode="json"),
                        },
                    )
                )
        return records

    def extract_download_assets(self, result: FetchResult) -> list[DownloadAssetRecord]:
        bundle = _bundle_from_result(result)
        assets: list[DownloadAssetRecord] = []
        for profile_result in bundle.profiles:
            for download in profile_result.download_results:
                assets.append(
                    DownloadAssetRecord(
                        video_external_id=f"video:{download.viewkey}",
                        status=download.status,
                        file_path=download.file_path,
                        quality=download.quality,
                        format_id=download.format_id,
                        size_bytes=download.size_bytes,
                        sha256=download.sha256,
                        error=download.error,
                    )
                )
        return assets

    def _download_videos(self, bundle: PhCollectionBundle) -> None:
        options = self.config.options
        downloader = VideoDownloader(
            source_id=self.config.id,
            download_dir=str(options.get("download_dir", "data/downloads")),
            quality=str(options.get("download_quality", "best[height<=720]/best")),
            cookies_path=_optional_path(options.get("cookies_path")),
            retries=int(options.get("download_retries", options.get("retries", 2))),
        )
        for profile_result in bundle.profiles:
            profile_result.download_results = [
                downloader.download(video)
                for video in profile_result.videos
            ]

    def _validate_options(self) -> None:
        profile_urls = _profile_urls(self.config.options)
        if not profile_urls:
            raise ValueError("ph_profile source requires `profile_urls` or `profile_url`")
        for profile_url in profile_urls:
            if "pornhub.com" not in profile_url:
                raise ValueError(f"ph_profile source only accepts pornhub.com URLs: {profile_url}")


def _bundle_from_result(result: FetchResult) -> PhCollectionBundle:
    payload = json.loads(result.content.decode("utf-8"))
    return PhCollectionBundle.model_validate(payload)


def _profile_urls(options: dict[str, Any]) -> list[str]:
    value = options.get("profile_urls", options.get("profile_url", []))
    if isinstance(value, str):
        return [value]
    if isinstance(value, list):
        return [str(item) for item in value if item]
    return []


def _optional_path(value: Any) -> str:
    return str(value) if value else ""
