from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path
from typing import Optional
from uuid import uuid4

from .models import DownloadAssetRecord, NormalizedRecord, utc_now_iso


class CollectionStore:
    def __init__(self, database_path: str) -> None:
        self.database_path = database_path
        Path(database_path).parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(database_path)
        self.connection.row_factory = sqlite3.Row

    def close(self) -> None:
        self.connection.close()

    def initialize(self) -> None:
        self.connection.executescript(
            """
            PRAGMA journal_mode = WAL;

            CREATE TABLE IF NOT EXISTS sources (
                id TEXT PRIMARY KEY,
                type TEXT NOT NULL,
                enabled INTEGER NOT NULL,
                config_json TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS collection_runs (
                id TEXT PRIMARY KEY,
                source_id TEXT NOT NULL,
                started_at TEXT NOT NULL,
                finished_at TEXT,
                status TEXT NOT NULL,
                fetched_count INTEGER NOT NULL DEFAULT 0,
                stored_count INTEGER NOT NULL DEFAULT 0,
                error TEXT,
                FOREIGN KEY (source_id) REFERENCES sources(id)
            );

            CREATE TABLE IF NOT EXISTS raw_payloads (
                id TEXT PRIMARY KEY,
                run_id TEXT NOT NULL,
                source_id TEXT NOT NULL,
                fetched_at TEXT NOT NULL,
                content_type TEXT NOT NULL,
                sha256 TEXT NOT NULL,
                body_path TEXT NOT NULL,
                metadata_json TEXT NOT NULL,
                UNIQUE(source_id, sha256),
                FOREIGN KEY (run_id) REFERENCES collection_runs(id)
            );

            CREATE TABLE IF NOT EXISTS records (
                id TEXT PRIMARY KEY,
                source_id TEXT NOT NULL,
                external_id TEXT NOT NULL,
                title TEXT,
                url TEXT,
                published_at TEXT,
                payload_hash TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                raw_payload_id TEXT NOT NULL,
                first_seen_at TEXT NOT NULL,
                last_seen_at TEXT NOT NULL,
                UNIQUE(source_id, external_id),
                FOREIGN KEY (raw_payload_id) REFERENCES raw_payloads(id)
            );

            CREATE TABLE IF NOT EXISTS download_assets (
                id TEXT PRIMARY KEY,
                run_id TEXT NOT NULL,
                source_id TEXT NOT NULL,
                video_external_id TEXT NOT NULL,
                file_path TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL,
                quality TEXT,
                format_id TEXT,
                size_bytes INTEGER,
                sha256 TEXT,
                error TEXT,
                first_seen_at TEXT NOT NULL,
                last_seen_at TEXT NOT NULL,
                UNIQUE(source_id, video_external_id, file_path),
                FOREIGN KEY (run_id) REFERENCES collection_runs(id)
            );
            """
        )
        self.connection.commit()

    def upsert_source(self, source_id: str, source_type: str, enabled: bool, config: dict) -> None:
        now = utc_now_iso()
        self.connection.execute(
            """
            INSERT INTO sources (id, type, enabled, config_json, updated_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                type = excluded.type,
                enabled = excluded.enabled,
                config_json = excluded.config_json,
                updated_at = excluded.updated_at
            """,
            (source_id, source_type, int(enabled), json.dumps(config, ensure_ascii=False, sort_keys=True), now),
        )
        self.connection.commit()

    def start_run(self, source_id: str) -> str:
        run_id = str(uuid4())
        self.connection.execute(
            """
            INSERT INTO collection_runs (id, source_id, started_at, status)
            VALUES (?, ?, ?, ?)
            """,
            (run_id, source_id, utc_now_iso(), "running"),
        )
        self.connection.commit()
        return run_id

    def finish_run(
        self,
        run_id: str,
        status: str,
        fetched_count: int,
        stored_count: int,
        error: Optional[str] = None,
    ) -> None:
        self.connection.execute(
            """
            UPDATE collection_runs
            SET finished_at = ?, status = ?, fetched_count = ?, stored_count = ?, error = ?
            WHERE id = ?
            """,
            (utc_now_iso(), status, fetched_count, stored_count, error, run_id),
        )
        self.connection.commit()

    def save_raw_payload(
        self,
        run_id: str,
        source_id: str,
        content_type: str,
        content: bytes,
        body_path: str,
        metadata: dict,
    ) -> str:
        raw_id = str(uuid4())
        digest = hashlib.sha256(content).hexdigest()
        self.connection.execute(
            """
            INSERT OR IGNORE INTO raw_payloads (
                id, run_id, source_id, fetched_at, content_type, sha256, body_path, metadata_json
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                raw_id,
                run_id,
                source_id,
                utc_now_iso(),
                content_type,
                digest,
                body_path,
                json.dumps(metadata, ensure_ascii=False, sort_keys=True),
            ),
        )
        existing = self.connection.execute(
            "SELECT id FROM raw_payloads WHERE source_id = ? AND sha256 = ?",
            (source_id, digest),
        ).fetchone()
        self.connection.commit()
        return str(existing["id"]) if existing else raw_id

    def upsert_records(self, raw_payload_id: str, records: list[NormalizedRecord]) -> int:
        now = utc_now_iso()
        stored = 0
        for record in records:
            payload_json = json.dumps(record.payload, ensure_ascii=False, sort_keys=True)
            payload_hash = hashlib.sha256(payload_json.encode("utf-8")).hexdigest()
            record_id = str(uuid4())
            self.connection.execute(
                """
                INSERT INTO records (
                    id, source_id, external_id, title, url, published_at, payload_hash,
                    payload_json, raw_payload_id, first_seen_at, last_seen_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(source_id, external_id) DO UPDATE SET
                    title = excluded.title,
                    url = excluded.url,
                    published_at = excluded.published_at,
                    payload_hash = excluded.payload_hash,
                    payload_json = excluded.payload_json,
                    raw_payload_id = excluded.raw_payload_id,
                    last_seen_at = excluded.last_seen_at
                """,
                (
                    record_id,
                    record.source_id,
                    record.external_id,
                    record.title,
                    record.url,
                    record.published_at,
                    payload_hash,
                    payload_json,
                    raw_payload_id,
                    now,
                    now,
                ),
            )
            stored += 1
        self.connection.commit()
        return stored

    def upsert_download_assets(
        self,
        run_id: str,
        source_id: str,
        assets: list[DownloadAssetRecord],
    ) -> int:
        now = utc_now_iso()
        stored = 0
        for asset in assets:
            asset_id = str(uuid4())
            self.connection.execute(
                """
                INSERT INTO download_assets (
                    id, run_id, source_id, video_external_id, file_path, status,
                    quality, format_id, size_bytes, sha256, error, first_seen_at, last_seen_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(source_id, video_external_id, file_path) DO UPDATE SET
                    run_id = excluded.run_id,
                    status = excluded.status,
                    quality = excluded.quality,
                    format_id = excluded.format_id,
                    size_bytes = excluded.size_bytes,
                    sha256 = excluded.sha256,
                    error = excluded.error,
                    last_seen_at = excluded.last_seen_at
                """,
                (
                    asset_id,
                    run_id,
                    source_id,
                    asset.video_external_id,
                    asset.file_path or "",
                    asset.status,
                    asset.quality,
                    asset.format_id,
                    asset.size_bytes,
                    asset.sha256,
                    asset.error,
                    now,
                    now,
                ),
            )
            stored += 1
        self.connection.commit()
        return stored

    def list_runs(self, limit: int = 20) -> list[sqlite3.Row]:
        return list(
            self.connection.execute(
                """
                SELECT id, source_id, started_at, finished_at, status, fetched_count, stored_count, error
                FROM collection_runs
                ORDER BY started_at DESC
                LIMIT ?
                """,
                (limit,),
            )
        )

    def export_records(self, output_path: str) -> int:
        rows = self.connection.execute(
            """
            SELECT source_id, external_id, title, url, published_at, payload_json, first_seen_at, last_seen_at
            FROM records
            ORDER BY source_id, external_id
            """
        )
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        count = 0
        with Path(output_path).open("w", encoding="utf-8") as handle:
            for row in rows:
                item = dict(row)
                item["payload"] = json.loads(item.pop("payload_json"))
                handle.write(json.dumps(item, ensure_ascii=False, sort_keys=True) + "\n")
                count += 1
        return count
