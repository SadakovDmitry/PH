from __future__ import annotations

import unittest

from ph_data_collection.ph.parser import (
    parse_profile_page,
    parse_related_payload,
    parse_video_detail_page,
    parse_video_list_page,
)


class PornhubParserTest(unittest.TestCase):
    def test_parse_profile_page(self) -> None:
        html = """
        <html>
          <head>
            <meta property="og:title" content="Example Model - Pornhub.com">
            <meta property="og:image" content="https://img.example/avatar.jpg">
          </head>
          <body>
            <h1>Example Model</h1>
            <div class="bio">Bio text</div>
            <span>12 videos</span>
            <a href="https://social.example/model">Social</a>
          </body>
        </html>
        """

        profile = parse_profile_page(html, "https://www.pornhub.com/model/example-model")

        self.assertEqual(profile.username, "example-model")
        self.assertEqual(profile.display_name, "Example Model")
        self.assertEqual(profile.avatar_url, "https://img.example/avatar.jpg")
        self.assertEqual(profile.bio, "Bio text")
        self.assertEqual(profile.stats["videos"], 12)

    def test_parse_video_list_page(self) -> None:
        html = """
        <ul>
          <li data-video-id="123">
            <a href="/view_video.php?viewkey=abc123" title="Video title">
              <img data-src="https://img.example/thumb.jpg" data-mediabook="mb1">
            </a>
            <span class="duration">01:23</span>
          </li>
        </ul>
        """

        videos = parse_video_list_page(html, "https://www.pornhub.com/model/example/videos")

        self.assertEqual(len(videos), 1)
        self.assertEqual(videos[0].viewkey, "abc123")
        self.assertEqual(videos[0].video_id, "123")
        self.assertEqual(videos[0].title, "Video title")
        self.assertEqual(videos[0].duration, "01:23")

    def test_parse_video_detail_page(self) -> None:
        html = """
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
                "thumbnailUrl": ["https://img.example/detail.jpg"],
                "author": {"name": "Author", "url": "https://www.pornhub.com/model/author"}
              }
            </script>
            <script>
              var VIDEO_SHOW = {"videoTitleOriginal": "Original title"};
              var flashvars_123 = {
                "video_id": "123",
                "mediaDefinitions": [
                  {"quality": "720", "format": "mp4", "videoUrl": "https://media.example/video.mp4", "defaultQuality": true}
                ]
              };
            </script>
          </head>
          <body>
            <div id="player" data-video-id="123"></div>
            <div data-label="Pornstar"><a href="/pornstar/actor-a">Actor A</a></div>
            <div data-label="Category"><a href="/categories/example">Example Category</a></div>
            <div data-label="Tag"><a href="/video/search?search=tag-a">Tag A</a></div>
            <span class="rating">95%</span>
            <span class="votesUp">1,234</span>
            <span class="votesDown">56</span>
          </body>
        </html>
        """

        detail = parse_video_detail_page(html, "https://www.pornhub.com/view_video.php?viewkey=abc123")

        self.assertEqual(detail.viewkey, "abc123")
        self.assertEqual(detail.video_id, "123")
        self.assertEqual(detail.title, "Detail title")
        self.assertEqual(detail.original_title, "Original title")
        self.assertEqual(detail.actors[0].name, "Actor A")
        self.assertEqual(detail.categories, ["Example Category"])
        self.assertEqual(detail.tags, ["Tag A"])
        self.assertEqual(detail.votes_up, 1234)
        self.assertEqual(detail.total_votes, 1290)
        self.assertEqual(detail.media_definitions[0].video_url, "https://media.example/video.mp4")

    def test_parse_related_json_payload(self) -> None:
        payload = """
        {
          "videos": [
            {
              "id": "321",
              "viewkey": "def456",
              "title": "Related",
              "url": "/view_video.php?viewkey=def456",
              "default_thumb": "https://img.example/related.jpg",
              "duration": "02:00"
            }
          ]
        }
        """

        related = parse_related_payload(payload, "https://www.pornhub.com/video/relateds?ajax=1&id=123")

        self.assertEqual(len(related), 1)
        self.assertEqual(related[0].viewkey, "def456")
        self.assertEqual(related[0].video_id, "321")
        self.assertEqual(related[0].url, "https://www.pornhub.com/view_video.php?viewkey=def456")


if __name__ == "__main__":
    unittest.main()
