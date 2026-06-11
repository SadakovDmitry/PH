from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Optional

from .http_client import HttpClient
from .models import AppConfig
from .sources import build_source
from .storage import CollectionStore


class DataCollector:
    def __init__(self, config: AppConfig) -> None:
        self.config = config
        self.client = HttpClient(user_agent=config.user_agent)
        self.store = CollectionStore(config.database_path)

    def close(self) -> None:
        self.client.close()
        self.store.close()

    def initialize(self) -> None:
        self.store.initialize()
        for source in self.config.sources:
            self.store.upsert_source(source.id, source.type, source.enabled, source.options)

    def collect(self, source_ids: Optional[set[str]] = None) -> list[dict[str, object]]:
        self.initialize()
        summaries = []
        for source_config in self.config.sources:
            if not source_config.enabled:
                continue
            if source_ids and source_config.id not in source_ids:
                continue
            summaries.append(self._collect_source(source_config.id))
        return summaries

    def _collect_source(self, source_id: str) -> dict[str, object]:
        source_config = next(item for item in self.config.sources if item.id == source_id)
        source = build_source(source_config)
        run_id = self.store.start_run(source_id)
        fetched_count = 0
        stored_count = 0
        try:
            result = source.fetch(self.client)
            raw_path = self._write_raw_payload(source_id, result.content, result.content_type)
            raw_id = self.store.save_raw_payload(
                run_id=run_id,
                source_id=source_id,
                content_type=result.content_type,
                content=result.content,
                body_path=raw_path,
                metadata=result.metadata,
            )
            records = source.extract_records(result)
            fetched_count = len(records)
            stored_count = self.store.upsert_records(raw_id, records)
            download_assets_count = 0
            extract_download_assets = getattr(source, "extract_download_assets", None)
            if callable(extract_download_assets):
                download_assets_count = self.store.upsert_download_assets(
                    run_id,
                    source_id,
                    extract_download_assets(result),
                )
            self.store.finish_run(run_id, "success", fetched_count, stored_count)
            return {
                "run_id": run_id,
                "source_id": source_id,
                "status": "success",
                "fetched_count": fetched_count,
                "stored_count": stored_count,
                "download_assets_count": download_assets_count,
                "raw_path": raw_path,
            }
        except Exception as error:
            self.store.finish_run(run_id, "failed", fetched_count, stored_count, str(error))
            return {
                "run_id": run_id,
                "source_id": source_id,
                "status": "failed",
                "fetched_count": fetched_count,
                "stored_count": stored_count,
                "error": str(error),
            }

    def _write_raw_payload(self, source_id: str, content: bytes, content_type: str) -> str:
        extension = _extension_for_content_type(content_type)
        digest = hashlib.sha256(content).hexdigest()[:16]
        directory = Path(self.config.raw_dir) / source_id
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / f"{digest}{extension}"
        path.write_bytes(content)
        return str(path)


def _extension_for_content_type(content_type: str) -> str:
    normalized = content_type.split(";", 1)[0].strip().lower()
    return {
        "application/json": ".json",
        "application/ld+json": ".json",
        "text/csv": ".csv",
        "text/html": ".html",
    }.get(normalized, ".bin")
