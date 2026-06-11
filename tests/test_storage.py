from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from ph_data_collection.models import DownloadAssetRecord
from ph_data_collection.storage import CollectionStore


class StorageTest(unittest.TestCase):
    def test_upsert_download_assets(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            store = CollectionStore(str(Path(temp_dir) / "collection.sqlite3"))
            try:
                store.initialize()
                store.upsert_source("ph_test", "ph_profile", True, {})
                run_id = store.start_run("ph_test")
                stored = store.upsert_download_assets(
                    run_id,
                    "ph_test",
                    [
                        DownloadAssetRecord(
                            video_external_id="video:abc123",
                            status="success",
                            file_path="data/downloads/ph_test/abc123/video.mp4",
                            quality="best[height<=720]/best",
                            format_id="22",
                            size_bytes=10,
                            sha256="abc",
                        )
                    ],
                )
                store.upsert_download_assets(
                    run_id,
                    "ph_test",
                    [
                        DownloadAssetRecord(
                            video_external_id="video:abc123",
                            status="skipped_existing",
                            file_path="data/downloads/ph_test/abc123/video.mp4",
                            quality="best[height<=720]/best",
                            size_bytes=10,
                            sha256="abc",
                        )
                    ],
                )

                rows = list(store.connection.execute("SELECT * FROM download_assets"))
            finally:
                store.close()

        self.assertEqual(stored, 1)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["status"], "skipped_existing")


if __name__ == "__main__":
    unittest.main()
