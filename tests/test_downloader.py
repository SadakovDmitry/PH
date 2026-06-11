from __future__ import annotations

import hashlib
import tempfile
import unittest
from pathlib import Path

from ph_data_collection.ph.downloader import VideoDownloader
from ph_data_collection.ph.schema import PhVideoDetail


class VideoDownloaderTest(unittest.TestCase):
    def test_skips_existing_video_file(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            video_dir = Path(temp_dir) / "ph_test" / "abc123"
            video_dir.mkdir(parents=True)
            existing = video_dir / "existing.mp4"
            existing.write_bytes(b"video")
            downloader = VideoDownloader(
                source_id="ph_test",
                download_dir=temp_dir,
                quality="best[height<=720]/best",
            )

            result = downloader.download(
                PhVideoDetail(
                    viewkey="abc123",
                    url="https://www.pornhub.com/view_video.php?viewkey=abc123",
                    title="Video",
                )
            )

            self.assertEqual(result.status, "skipped_existing")
            self.assertEqual(result.file_path, str(existing))
            self.assertEqual(result.size_bytes, 5)
            self.assertEqual(result.sha256, hashlib.sha256(b"video").hexdigest())


if __name__ == "__main__":
    unittest.main()
