from __future__ import annotations

import unittest

from ph_data_collection.models import FetchResult, SourceConfig
from ph_data_collection.sources import CsvFileSource, HttpHtmlCssSource


class SourceExtractionTest(unittest.TestCase):
    def test_csv_source_normalizes_records(self) -> None:
        source = CsvFileSource(
            SourceConfig.model_validate(
                {
                    "id": "test_csv",
                    "type": "csv_file",
                    "options": {
                        "field_map": {
                            "external_id": "id",
                            "title": "title",
                            "url": "url",
                            "published_at": "published_at",
                            "payload": ".",
                        }
                    },
                }
            )
        )
        result = FetchResult(
            content=b"id,title,url,published_at\n1,Hello,https://example.com,2026-06-10\n",
            content_type="text/csv",
        )

        records = source.extract_records(result)

        self.assertEqual(len(records), 1)
        self.assertEqual(records[0].external_id, "1")
        self.assertEqual(records[0].title, "Hello")

    def test_html_css_source_extracts_records(self) -> None:
        source = HttpHtmlCssSource(
            SourceConfig.model_validate(
                {
                    "id": "test_html",
                    "type": "http_html_css",
                    "options": {
                        "url": "https://example.com/",
                        "record_selector": "article",
                        "field_map": {
                            "external_id": {"selector": "a", "attribute": "href"},
                            "title": "h2",
                            "url": {"selector": "a", "attribute": "href"},
                        },
                    },
                }
            )
        )
        html = b"<article><h2>Title</h2><a href='https://example.com/a'>Read</a></article>"
        result = FetchResult(content=html, content_type="text/html")

        records = source.extract_records(result)

        self.assertEqual(len(records), 1)
        self.assertEqual(records[0].external_id, "https://example.com/a")
        self.assertEqual(records[0].title, "Title")


if __name__ == "__main__":
    unittest.main()
