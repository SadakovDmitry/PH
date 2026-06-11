from __future__ import annotations

import csv
import hashlib
import html.parser
import io
import json
from abc import ABC, abstractmethod
from typing import Any, Optional
from xml.etree import ElementTree
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from .config import get_by_path
from .http_client import HttpClient
from .models import FetchResult, NormalizedRecord, SourceConfig


class DataSource(ABC):
    def __init__(self, config: SourceConfig) -> None:
        self.config = config

    @abstractmethod
    def fetch(self, client: HttpClient) -> FetchResult:
        raise NotImplementedError

    @abstractmethod
    def extract_records(self, result: FetchResult) -> list[NormalizedRecord]:
        raise NotImplementedError


class CsvFileSource(DataSource):
    def fetch(self, client: HttpClient) -> FetchResult:
        path = self.config.options["path"]
        with open(path, "rb") as handle:
            content = handle.read()
        return FetchResult(content=content, content_type="text/csv", metadata={"path": path})

    def extract_records(self, result: FetchResult) -> list[NormalizedRecord]:
        text = result.content.decode(self.config.options.get("encoding", "utf-8-sig"))
        rows = list(csv.DictReader(io.StringIO(text)))
        return [_normalize_record(self.config.id, row, self.config.options.get("field_map", {})) for row in rows]


class HttpJsonSource(DataSource):
    def fetch(self, client: HttpClient) -> FetchResult:
        response = client.get(
            self.config.options["url"],
            headers=self.config.options.get("headers", {}),
            rate_limit_seconds=float(self.config.options.get("rate_limit_seconds", 1)),
            retries=int(self.config.options.get("retries", 2)),
        )
        return FetchResult(
            content=response.body,
            content_type=response.content_type,
            metadata={"status": response.status, "url": response.final_url},
        )

    def extract_records(self, result: FetchResult) -> list[NormalizedRecord]:
        payload = json.loads(result.content.decode(self.config.options.get("encoding", "utf-8")))
        selected = get_by_path(payload, self.config.options.get("record_selector", "."), payload)
        if isinstance(selected, dict):
            selected = [selected]
        if not isinstance(selected, list):
            raise ValueError("JSON record_selector must point to a list or object")
        return [
            _normalize_record(self.config.id, item, self.config.options.get("field_map", {}))
            for item in selected
            if isinstance(item, dict)
        ]


class HttpHtmlLinksSource(DataSource):
    def fetch(self, client: HttpClient) -> FetchResult:
        response = client.get(
            self.config.options["url"],
            headers=self.config.options.get("headers", {}),
            rate_limit_seconds=float(self.config.options.get("rate_limit_seconds", 1)),
            retries=int(self.config.options.get("retries", 2)),
        )
        return FetchResult(
            content=response.body,
            content_type=response.content_type,
            metadata={"status": response.status, "url": response.final_url},
        )

    def extract_records(self, result: FetchResult) -> list[NormalizedRecord]:
        base_url = self.config.options["url"]
        text = result.content.decode(self.config.options.get("encoding", "utf-8"), errors="replace")
        parser = LinkExtractor(base_url)
        parser.feed(text)
        records = []
        for link in parser.links:
            payload = {"title": link["title"], "url": link["url"]}
            records.append(_normalize_record(self.config.id, payload, {"title": "title", "url": "url"}))
        return records


class HttpHtmlCssSource(DataSource):
    def fetch(self, client: HttpClient) -> FetchResult:
        response = client.get(
            self.config.options["url"],
            headers=self.config.options.get("headers", {}),
            rate_limit_seconds=float(self.config.options.get("rate_limit_seconds", 1)),
            retries=int(self.config.options.get("retries", 2)),
        )
        return FetchResult(
            content=response.body,
            content_type=response.content_type,
            metadata={"status": response.status, "url": response.final_url},
        )

    def extract_records(self, result: FetchResult) -> list[NormalizedRecord]:
        text = result.content.decode(self.config.options.get("encoding", "utf-8"), errors="replace")
        soup = BeautifulSoup(text, self.config.options.get("parser", "html.parser"))
        record_selector = self.config.options["record_selector"]
        field_map = self.config.options.get("field_map", {})
        records = []
        for index, node in enumerate(soup.select(record_selector)):
            payload: dict[str, Any] = {"index": index}
            for target_field, selector_spec in field_map.items():
                payload[target_field] = _extract_from_node(node, selector_spec)
            records.append(_normalize_record(self.config.id, payload, _identity_field_map(field_map)))
        return records


class HttpSitemapSource(DataSource):
    def fetch(self, client: HttpClient) -> FetchResult:
        response = client.get(
            self.config.options["url"],
            headers=self.config.options.get("headers", {}),
            rate_limit_seconds=float(self.config.options.get("rate_limit_seconds", 1)),
            retries=int(self.config.options.get("retries", 2)),
        )
        return FetchResult(
            content=response.body,
            content_type=response.content_type,
            metadata={"status": response.status, "url": response.final_url},
        )

    def extract_records(self, result: FetchResult) -> list[NormalizedRecord]:
        root = ElementTree.fromstring(result.content)
        namespace = _xml_namespace(root.tag)
        loc_tag = f"{{{namespace}}}loc" if namespace else "loc"
        lastmod_tag = f"{{{namespace}}}lastmod" if namespace else "lastmod"
        records = []
        for url_node in root:
            loc = url_node.findtext(loc_tag)
            if not loc:
                continue
            lastmod = url_node.findtext(lastmod_tag)
            payload = {"url": loc, "published_at": lastmod}
            records.append(_normalize_record(self.config.id, payload, {"external_id": "url", "url": "url", "published_at": "published_at"}))
        return records


class LinkExtractor(html.parser.HTMLParser):
    def __init__(self, base_url: str) -> None:
        super().__init__()
        self.base_url = base_url
        self.links: list[dict[str, str]] = []
        self._active_href: Optional[str] = None
        self._active_text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, Optional[str]]]) -> None:
        if tag.lower() != "a":
            return
        attrs_dict = dict(attrs)
        href = attrs_dict.get("href")
        if href:
            self._active_href = urljoin(self.base_url, href)
            self._active_text = []

    def handle_data(self, data: str) -> None:
        if self._active_href:
            self._active_text.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "a" and self._active_href:
            title = " ".join("".join(self._active_text).split())
            if title:
                self.links.append({"title": title, "url": self._active_href})
            self._active_href = None
            self._active_text = []


def build_source(config: SourceConfig) -> DataSource:
    source_types = {
        "csv_file": CsvFileSource,
        "http_json": HttpJsonSource,
        "http_html_links": HttpHtmlLinksSource,
        "http_html_css": HttpHtmlCssSource,
        "http_sitemap": HttpSitemapSource,
    }
    if config.type == "ph_profile":
        from .ph.source import PornhubProfileSource

        return PornhubProfileSource(config)
    try:
        return source_types[config.type](config)
    except KeyError as error:
        raise ValueError(f"Unknown source type: {config.type}") from error


def _normalize_record(source_id: str, payload: dict[str, Any], field_map: dict[str, str]) -> NormalizedRecord:
    mapped_payload = get_by_path(payload, field_map.get("payload", "."), payload)
    if not isinstance(mapped_payload, dict):
        mapped_payload = {"value": mapped_payload}

    external_id = get_by_path(payload, field_map.get("external_id"), None)
    if external_id is None:
        external_id = hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()

    return NormalizedRecord(
        source_id=source_id,
        external_id=str(external_id),
        title=_optional_string(get_by_path(payload, field_map.get("title"), None)),
        url=_optional_string(get_by_path(payload, field_map.get("url"), None)),
        published_at=_optional_string(get_by_path(payload, field_map.get("published_at"), None)),
        payload=mapped_payload,
    )


def _optional_string(value: Any) -> Optional[str]:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _extract_from_node(node: Any, selector_spec: Any) -> Optional[str]:
    if isinstance(selector_spec, str):
        selector = selector_spec
        attribute = None
    else:
        selector = selector_spec.get("selector")
        attribute = selector_spec.get("attribute")

    selected = node if selector in (None, ".") else node.select_one(selector)
    if selected is None:
        return None
    if attribute:
        value = selected.get(attribute)
    else:
        value = selected.get_text(" ", strip=True)
    return _optional_string(value)


def _identity_field_map(field_map: dict[str, Any]) -> dict[str, str]:
    return {field_name: field_name for field_name in field_map}


def _xml_namespace(tag: str) -> Optional[str]:
    if tag.startswith("{") and "}" in tag:
        return tag[1:].split("}", 1)[0]
    return None
