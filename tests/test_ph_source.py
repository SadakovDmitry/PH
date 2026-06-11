from __future__ import annotations

import json
import unittest

from ph_data_collection.models import FetchResult, SourceConfig
from ph_data_collection.ph.source import PornhubProfileSource


class PornhubSourceTest(unittest.TestCase):
    def test_extract_records_and_download_assets(self) -> None:
        source = PornhubProfileSource(
            SourceConfig.model_validate(
                {
                    "id": "ph_test",
                    "type": "ph_profile",
                    "options": {
                        "profile_urls": ["https://www.pornhub.com/model/example"],
                    },
                }
            )
        )
        bundle = {
            "source_type": "ph_profile",
            "profiles": [
                {
                    "profile": {
                        "profile_url": "https://www.pornhub.com/model/example",
                        "username": "example",
                        "display_name": "Example",
                    },
                    "list_pages": ["https://www.pornhub.com/model/example/videos"],
                    "videos": [
                        {
                            "viewkey": "abc123",
                            "url": "https://www.pornhub.com/view_video.php?viewkey=abc123",
                            "title": "Video",
                            "media_definitions": [],
                        }
                    ],
                    "download_results": [
                        {
                            "viewkey": "abc123",
                            "status": "success",
                            "file_path": "data/downloads/ph_test/abc123/video.mp4",
                            "quality": "best[height<=720]/best",
                            "format_id": "22",
                            "size_bytes": 10,
                            "sha256": "abc",
                        }
                    ],
                    "errors": [],
                }
            ],
            "errors": [],
        }
        result = FetchResult(
            content=json.dumps(bundle).encode("utf-8"),
            content_type="application/json",
        )

        records = source.extract_records(result)
        assets = source.extract_download_assets(result)

        self.assertEqual([record.external_id for record in records], ["profile:example", "video:abc123"])
        self.assertEqual(records[1].payload["download"]["status"], "success")
        self.assertEqual(len(assets), 1)
        self.assertEqual(assets[0].video_external_id, "video:abc123")


if __name__ == "__main__":
    unittest.main()
