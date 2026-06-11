from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path

from ph_data_collection.models import FetchResult, NormalizedRecord, SourceConfig
from ph_data_collection.ph.downloader import VideoDownloader
from ph_data_collection.ph.parser import (
    parse_profile_page,
    parse_related_payload,
    parse_video_detail_page,
    parse_video_list_page,
)
from ph_data_collection.ph.schema import PhVideoDetail
from ph_data_collection.ph.scraper import _load_netscape_cookies
from ph_data_collection.ph.source import PornhubProfileSource
from ph_data_collection.storage import CollectionStore


class UsefulRepositoriesTableCoverageTest(unittest.TestCase):
    def test_table_row_profile_model_fields(self) -> None:
        html = """
        <html>
          <head>
            <meta property="og:title" content="Example Model - Pornhub.com">
            <meta property="og:image" content="https://img.example/avatar.jpg">
          </head>
          <body>
            <h1>Example Model</h1>
            <div class="verified"></div>
            <div style="background-image:url('/cover.jpg')"></div>
            <div class="bio">Profile bio text</div>
            <span>12 videos</span>
            <span>1,234 views</span>
            <span>56 subscribers</span>
            <a href="https://social.example/model">Social</a>
          </body>
        </html>
        """

        profile = parse_profile_page(html, "https://www.pornhub.com/model/example-model")

        self.assertEqual(profile.profile_url, "https://www.pornhub.com/model/example-model")
        self.assertEqual(profile.username, "example-model")
        self.assertEqual(profile.display_name, "Example Model")
        self.assertEqual(profile.avatar_url, "https://img.example/avatar.jpg")
        self.assertEqual(profile.cover_url, "https://www.pornhub.com/cover.jpg")
        self.assertTrue(profile.verified)
        self.assertEqual(profile.bio, "Profile bio text")
        self.assertIn({"title": "Social", "url": "https://social.example/model"}, profile.links)
        self.assertEqual(profile.stats["videos"], 12)
        self.assertEqual(profile.stats["views"], 1234)
        self.assertEqual(profile.stats["subscribers"], 56)

    def test_table_row_model_video_list_fields(self) -> None:
        videos = parse_video_list_page(_video_card_html(), "https://www.pornhub.com/model/example/videos")

        self.assertEqual(len(videos), 1)
        self.assertEqual(videos[0].viewkey, "abc123")
        self.assertEqual(videos[0].video_id, "987")
        self.assertEqual(videos[0].title, "Listing title")
        self.assertEqual(videos[0].url, "https://www.pornhub.com/view_video.php?viewkey=abc123")
        self.assertEqual(videos[0].thumbnail_url, "https://img.example/thumb.jpg")
        self.assertEqual(videos[0].preview_url, "https://img.example/preview.mp4")
        self.assertEqual(videos[0].duration, "01:23")
        self.assertEqual(videos[0].published_at, "2026-06-01")

    def test_table_row_video_detail_metadata(self) -> None:
        detail = parse_video_detail_page(_video_detail_html(), "https://www.pornhub.com/view_video.php?viewkey=abc123")

        self.assertEqual(detail.title, "Detail title")
        self.assertEqual(detail.original_title, "Original title")
        self.assertEqual(detail.description, "Detail description")
        self.assertEqual(detail.upload_date, "2026-06-01")
        self.assertEqual(detail.duration, "PT1M23S")
        self.assertEqual(detail.thumbnail_url, "https://img.example/detail-1.jpg")
        self.assertEqual(detail.tags, ["Tag A"])
        self.assertEqual(detail.categories, ["Example Category"])
        self.assertEqual(detail.actors[0].name, "Actor A")
        self.assertEqual(detail.author.name, "Author")

    def test_table_row_video_unique_ids(self) -> None:
        listing = parse_video_list_page(_video_card_html(), "https://www.pornhub.com/model/example/videos")[0]
        detail = parse_video_detail_page(_video_detail_html(), "https://www.pornhub.com/view_video.php?viewkey=abc123")
        source = PornhubProfileSource(
            SourceConfig.model_validate(
                {
                    "id": "ph_test",
                    "type": "ph_profile",
                    "options": {"profile_urls": ["https://www.pornhub.com/model/example"]},
                }
            )
        )

        records = source.extract_records(_bundle_result())

        self.assertEqual(listing.viewkey, "abc123")
        self.assertEqual(listing.video_id, "987")
        self.assertEqual(detail.viewkey, "abc123")
        self.assertEqual(detail.video_id, "123")
        self.assertIn("video:abc123", [record.external_id for record in records])

    def test_table_row_rating_and_votes(self) -> None:
        detail = parse_video_detail_page(_video_detail_html(), "https://www.pornhub.com/view_video.php?viewkey=abc123")

        self.assertEqual(detail.rating, 95.0)
        self.assertEqual(detail.votes_up, 1234)
        self.assertEqual(detail.votes_down, 56)
        self.assertEqual(detail.total_votes, 1290)

    def test_table_row_author_channel_model_video(self) -> None:
        html = """
        <html>
          <body>
            <div id="player" data-video-id="123"></div>
            <div class="userInfo">
              <img src="https://img.example/author.jpg">
              <a href="/model/author">Author Name</a>
            </div>
          </body>
        </html>
        """

        detail = parse_video_detail_page(html, "https://www.pornhub.com/view_video.php?viewkey=abc123")

        self.assertEqual(detail.author.name, "Author Name")
        self.assertEqual(detail.author.url, "https://www.pornhub.com/model/author")
        self.assertEqual(detail.author.avatar_url, "https://img.example/author.jpg")

    def test_table_row_actors_pornstars(self) -> None:
        detail = parse_video_detail_page(_video_detail_html(), "https://www.pornhub.com/view_video.php?viewkey=abc123")

        self.assertEqual(detail.actors[0].name, "Actor A")
        self.assertEqual(detail.actors[0].url, "https://www.pornhub.com/pornstar/actor-a")
        self.assertEqual(detail.actors[0].avatar_url, "https://img.example/actor.jpg")

    def test_table_row_categories_and_tags(self) -> None:
        detail = parse_video_detail_page(_video_detail_html(), "https://www.pornhub.com/view_video.php?viewkey=abc123")

        self.assertEqual(detail.categories, ["Example Category"])
        self.assertEqual(detail.tags, ["Tag A"])

    def test_table_row_preview_mediabook_trailer(self) -> None:
        listing = parse_video_list_page(_video_card_html(), "https://www.pornhub.com/model/example/videos")[0]
        detail = parse_video_detail_page(
            _video_detail_html(),
            "https://www.pornhub.com/view_video.php?viewkey=abc123",
            list_item=listing,
        )

        self.assertEqual(listing.preview_url, "https://img.example/preview.mp4")
        self.assertEqual(listing.mediabook, "https://img.example/preview.mp4")
        self.assertEqual(listing.trailer_url, "https://img.example/trailer.mp4")
        self.assertEqual(detail.trailer_url, "https://img.example/trailer.mp4")

    def test_table_row_thumbnails_and_backgrounds(self) -> None:
        profile = parse_profile_page(
            """
            <html>
              <head><meta property="og:image" content="https://img.example/avatar.jpg"></head>
              <body><div style="background-image:url('/background.jpg')"></div></body>
            </html>
            """,
            "https://www.pornhub.com/model/example",
        )
        detail = parse_video_detail_page(_video_detail_html(), "https://www.pornhub.com/view_video.php?viewkey=abc123")

        self.assertEqual(profile.cover_url, "https://www.pornhub.com/background.jpg")
        self.assertEqual(
            detail.thumbnail_urls,
            ["https://img.example/detail-1.jpg", "https://img.example/detail-2.jpg"],
        )

    def test_table_row_quality_video_links(self) -> None:
        detail = parse_video_detail_page(_video_detail_html(), "https://www.pornhub.com/view_video.php?viewkey=abc123")

        self.assertEqual(detail.media_definitions[0].quality, "720")
        self.assertEqual(detail.media_definitions[0].format, "mp4")
        self.assertEqual(detail.media_definitions[0].video_url, "https://media.example/video-720.mp4")
        self.assertTrue(detail.media_definitions[0].default_quality)

    def test_table_row_related_videos(self) -> None:
        related = parse_related_payload(
            json.dumps(
                {
                    "videos": [
                        {
                            "id": "321",
                            "viewkey": "def456",
                            "title": "Related title",
                            "url": "/view_video.php?viewkey=def456",
                            "default_thumb": "https://img.example/related.jpg",
                            "duration": "02:00",
                        }
                    ]
                }
            ),
            "https://www.pornhub.com/video/relateds?ajax=1&id=123",
        )

        self.assertEqual(related[0].viewkey, "def456")
        self.assertEqual(related[0].title, "Related title")
        self.assertEqual(related[0].url, "https://www.pornhub.com/view_video.php?viewkey=def456")

    def test_table_row_search_category_video_list_parser(self) -> None:
        videos = parse_video_list_page(
            _video_card_html(),
            "https://www.pornhub.com/video/search?search=example&page=1",
        )

        self.assertEqual(videos[0].viewkey, "abc123")
        self.assertEqual(videos[0].source_page_url, "https://www.pornhub.com/video/search?search=example&page=1")

    @unittest.skip("Shorties parser is not implemented in v1; table row remains future scope.")
    def test_table_row_shorties(self) -> None:
        self.fail("Add a shorties-specific parser/source before enabling this test.")

    def test_table_row_history_and_dedup(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            store = CollectionStore(str(Path(temp_dir) / "collection.sqlite3"))
            try:
                store.initialize()
                store.upsert_source("ph_test", "ph_profile", True, {})
                run_id = store.start_run("ph_test")
                raw_id = store.save_raw_payload(
                    run_id=run_id,
                    source_id="ph_test",
                    content_type="application/json",
                    content=b"{}",
                    body_path=str(Path(temp_dir) / "raw.json"),
                    metadata={},
                )
                first_count = store.upsert_records(
                    raw_id,
                    [
                        NormalizedRecord(
                            source_id="ph_test",
                            external_id="video:abc123",
                            title="Old title",
                            url="https://www.pornhub.com/view_video.php?viewkey=abc123",
                            payload={"version": 1},
                        )
                    ],
                )
                second_count = store.upsert_records(
                    raw_id,
                    [
                        NormalizedRecord(
                            source_id="ph_test",
                            external_id="video:abc123",
                            title="New title",
                            url="https://www.pornhub.com/view_video.php?viewkey=abc123",
                            payload={"version": 2},
                        )
                    ],
                )
                rows = list(store.connection.execute("SELECT * FROM records"))
            finally:
                store.close()

        self.assertEqual(first_count, 1)
        self.assertEqual(second_count, 1)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["source_id"], "ph_test")
        self.assertEqual(rows[0]["title"], "New title")
        self.assertNotEqual(rows[0]["payload_hash"], hashlib.sha256(b'{"version": 1}').hexdigest())
        self.assertTrue(rows[0]["first_seen_at"])
        self.assertTrue(rows[0]["last_seen_at"])

    def test_table_row_cookies_browser_mode(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            cookies_path = Path(temp_dir) / "cookies.txt"
            cookies_path.write_text(
                "# Netscape HTTP Cookie File\n"
                ".pornhub.com\tTRUE\t/\tFALSE\t2147483647\tage_verified\t1\n",
                encoding="utf-8",
            )

            cookies = _load_netscape_cookies(cookies_path)

        self.assertEqual(cookies[0]["name"], "age_verified")
        self.assertEqual(cookies[0]["value"], "1")
        self.assertEqual(cookies[0]["domain"], ".pornhub.com")

    def test_table_row_download_pipeline(self) -> None:
        captured: dict[str, object] = {}

        class FakeYoutubeDL:
            def __init__(self, options: dict) -> None:
                captured["options"] = options

            def __enter__(self) -> "FakeYoutubeDL":
                return self

            def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
                return None

            def extract_info(self, url: str, download: bool = False) -> dict:
                captured["url"] = url
                captured["download"] = download
                output_dir = Path(str(captured["options"]["outtmpl"])).parent
                output_dir.mkdir(parents=True, exist_ok=True)
                (output_dir / "downloaded.mp4").write_bytes(b"video")
                return {"format_id": "22"}

        fake_module = types.ModuleType("yt_dlp")
        fake_module.YoutubeDL = FakeYoutubeDL
        previous_module = sys.modules.get("yt_dlp")
        sys.modules["yt_dlp"] = fake_module
        try:
            with tempfile.TemporaryDirectory() as temp_dir:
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
        finally:
            if previous_module is None:
                sys.modules.pop("yt_dlp", None)
            else:
                sys.modules["yt_dlp"] = previous_module

        self.assertEqual(captured["url"], "https://www.pornhub.com/view_video.php?viewkey=abc123")
        self.assertTrue(captured["download"])
        self.assertEqual(captured["options"]["format"], "best[height<=720]/best")
        self.assertEqual(result.status, "success")
        self.assertEqual(result.format_id, "22")
        self.assertEqual(result.size_bytes, 5)


def _video_card_html() -> str:
    return """
    <ul>
      <li data-video-id="987">
        <a href="/view_video.php?viewkey=abc123" title="Listing title">
          <img
            data-src="https://img.example/thumb.jpg"
            data-preview="https://img.example/preview.mp4"
            data-mediabook="https://img.example/preview.mp4"
            data-trailer="https://img.example/trailer.mp4"
            alt="Listing title">
        </a>
        <span class="duration">01:23</span>
        <span class="added">2026-06-01</span>
      </li>
    </ul>
    """


def _video_detail_html() -> str:
    return """
    <html>
      <head>
        <script type="application/ld+json">
          {
            "@context": "https://schema.org",
            "@type": "VideoObject",
            "name": "Detail title",
            "description": "Detail description",
            "uploadDate": "2026-06-01",
            "duration": "PT1M23S",
            "thumbnailUrl": [
              "https://img.example/detail-1.jpg",
              "https://img.example/detail-2.jpg"
            ],
            "author": {
              "name": "Author",
              "url": "https://www.pornhub.com/model/author"
            }
          }
        </script>
        <script>
          var VIDEO_SHOW = {"videoTitleOriginal": "Original title"};
          var flashvars_123 = {
            "video_id": "123",
            "trailerUrl": "https://img.example/trailer.mp4",
            "mediaDefinitions": [
              {
                "quality": "720",
                "format": "mp4",
                "videoUrl": "https://media.example/video-720.mp4",
                "defaultQuality": true
              }
            ]
          };
        </script>
      </head>
      <body>
        <div id="player" data-video-id="123"></div>
        <div data-label="Pornstar">
          <a href="/pornstar/actor-a"><img src="https://img.example/actor.jpg">Actor A</a>
        </div>
        <div data-label="Category"><a href="/categories/example">Example Category</a></div>
        <div data-label="Tag"><a href="/video/search?search=tag-a">Tag A</a></div>
        <span class="rating">95%</span>
        <span class="votesUp">1,234</span>
        <span class="votesDown">56</span>
      </body>
    </html>
    """


def _bundle_result() -> FetchResult:
    return FetchResult(
        content=json.dumps(
            {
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
                        "download_results": [],
                        "errors": [],
                    }
                ],
                "errors": [],
            }
        ).encode("utf-8"),
        content_type="application/json",
    )


if __name__ == "__main__":
    unittest.main()
