from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any, Optional

from .schema import PhDownloadResult, PhVideoDetail


class VideoDownloader:
    def __init__(
        self,
        source_id: str,
        download_dir: str,
        quality: str = "best[height<=720]/best",
        cookies_path: Optional[str] = None,
        retries: int = 2,
    ) -> None:
        self.source_id = source_id
        self.download_dir = Path(download_dir)
        self.quality = quality
        self.cookies_path = cookies_path
        self.retries = retries

    def download(self, video: PhVideoDetail) -> PhDownloadResult:
        video_dir = self.download_dir / self.source_id / _safe_path_part(video.viewkey)
        video_dir.mkdir(parents=True, exist_ok=True)
        existing = _best_existing_file(video_dir)
        if existing:
            return _result_from_file(
                viewkey=video.viewkey,
                status="skipped_existing",
                file_path=existing,
                quality=self.quality,
                format_id=None,
                error=None,
            )

        try:
            from yt_dlp import YoutubeDL
        except ImportError as error:
            return PhDownloadResult(
                viewkey=video.viewkey,
                status="failed",
                quality=self.quality,
                error=(
                    "yt-dlp is required for download_enabled ph_profile sources. "
                    "Install with `python3 -m pip install -e .`."
                ),
            )

        before = set(_downloaded_files(video_dir))
        ydl_opts: dict[str, Any] = {
            "format": self.quality,
            "outtmpl": str(video_dir / "%(title).200B [%(id)s].%(ext)s"),
            "noplaylist": True,
            "continuedl": True,
            "retries": self.retries,
            "fragment_retries": self.retries,
            "quiet": True,
            "no_warnings": True,
            "restrictfilenames": True,
            "windowsfilenames": True,
        }
        if self.cookies_path and Path(self.cookies_path).exists():
            ydl_opts["cookiefile"] = self.cookies_path

        try:
            with YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(video.url, download=True)
            file_path = _resolve_downloaded_file(video_dir, before)
            if not file_path:
                return PhDownloadResult(
                    viewkey=video.viewkey,
                    status="failed",
                    quality=self.quality,
                    format_id=_format_id(info),
                    error="yt-dlp finished without a detected output file",
                )
            return _result_from_file(
                viewkey=video.viewkey,
                status="success",
                file_path=file_path,
                quality=self.quality,
                format_id=_format_id(info),
                error=None,
            )
        except Exception as error:
            return PhDownloadResult(
                viewkey=video.viewkey,
                status="failed",
                quality=self.quality,
                error=str(error),
            )


def _resolve_downloaded_file(video_dir: Path, before: set[Path]) -> Optional[Path]:
    current = set(_downloaded_files(video_dir))
    new_files = [path for path in current if path not in before]
    if new_files:
        return max(new_files, key=lambda path: path.stat().st_mtime)
    return _best_existing_file(video_dir)


def _best_existing_file(video_dir: Path) -> Optional[Path]:
    files = _downloaded_files(video_dir)
    if not files:
        return None
    return max(files, key=lambda path: path.stat().st_size)


def _downloaded_files(video_dir: Path) -> list[Path]:
    if not video_dir.exists():
        return []
    ignored_suffixes = {".part", ".ytdl", ".tmp"}
    return [
        path
        for path in video_dir.iterdir()
        if path.is_file() and path.suffix not in ignored_suffixes and path.stat().st_size > 0
    ]


def _result_from_file(
    viewkey: str,
    status: str,
    file_path: Path,
    quality: str,
    format_id: Optional[str],
    error: Optional[str],
) -> PhDownloadResult:
    return PhDownloadResult(
        viewkey=viewkey,
        status=status,
        file_path=str(file_path),
        quality=quality,
        format_id=format_id,
        size_bytes=file_path.stat().st_size,
        sha256=_sha256_file(file_path),
        error=error,
    )


def _format_id(info: Any) -> Optional[str]:
    if isinstance(info, dict):
        value = info.get("format_id")
        return str(value) if value is not None else None
    return None


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _safe_path_part(value: str) -> str:
    cleaned = "".join(char if char.isalnum() or char in {"-", "_"} else "_" for char in value)
    return cleaned.strip("_") or "video"
