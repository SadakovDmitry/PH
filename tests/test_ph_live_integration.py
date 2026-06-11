from __future__ import annotations

import os
import unittest

from ph_data_collection.ph.downloader import VideoDownloader
from ph_data_collection.ph.scraper import PornhubScraper


class PornhubLiveIntegrationTest(unittest.TestCase):
    def test_live_profile_smoke_collects_real_profile_and_video_data(self) -> None:
        profile_url = os.environ.get("PH_LIVE_PROFILE_URL")
        if not profile_url:
            self.skipTest("Set PH_LIVE_PROFILE_URL to run the live PH smoke test.")

        scraper = PornhubScraper(
            user_agent=os.environ.get("PH_LIVE_USER_AGENT", "PHDataCollectorLiveTest/0.1"),
            headless=os.environ.get("PH_LIVE_HEADED") != "1",
            timeout_ms=int(os.environ.get("PH_LIVE_TIMEOUT_MS", "30000")),
            wait_ms=int(os.environ.get("PH_LIVE_WAIT_MS", "1500")),
            rate_limit_seconds=float(os.environ.get("PH_LIVE_RATE_LIMIT_SECONDS", "2")),
            cookies_path=os.environ.get("PH_LIVE_COOKIES_PATH"),
            browser_channel=os.environ.get("PH_LIVE_BROWSER_CHANNEL"),
            browser_executable_path=os.environ.get("PH_LIVE_BROWSER_EXECUTABLE_PATH"),
        )
        bundle = scraper.collect_profiles(
            profile_urls=[profile_url],
            max_pages=int(os.environ.get("PH_LIVE_MAX_PAGES", "1")),
            max_videos=int(os.environ.get("PH_LIVE_MAX_VIDEOS", "1")),
            include_video_details=True,
            include_related=True,
            include_media_definitions=True,
        )

        self.assertEqual(bundle.source_type, "ph_profile")
        self.assertEqual(len(bundle.profiles), 1)
        profile_result = bundle.profiles[0]
        self.assertTrue(profile_result.profile.username)
        self.assertTrue(profile_result.profile.profile_url)
        self.assertGreaterEqual(len(profile_result.list_pages), 1)
        self.assertGreaterEqual(len(profile_result.videos), 1)

        video = profile_result.videos[0]
        self.assertTrue(video.viewkey)
        self.assertTrue(video.url)
        self.assertTrue(video.title or video.extraction_errors)

        if os.environ.get("PH_LIVE_DOWNLOAD") == "1":
            downloader = VideoDownloader(
                source_id="ph_live",
                download_dir=os.environ.get("PH_LIVE_DOWNLOAD_DIR", "data/downloads"),
                quality=os.environ.get("PH_LIVE_DOWNLOAD_QUALITY", "best[height<=720]/best"),
                cookies_path=os.environ.get("PH_LIVE_COOKIES_PATH"),
            )
            result = downloader.download(video)
            self.assertIn(result.status, {"success", "skipped_existing"})
            self.assertTrue(result.file_path)


if __name__ == "__main__":
    unittest.main()
