from __future__ import annotations

import json
import re
from typing import Any, Iterable, Optional
from urllib.parse import parse_qs, urljoin, urlparse

from bs4 import BeautifulSoup

from .schema import (
    PhMediaDefinition,
    PhPerson,
    PhProfile,
    PhRelatedVideo,
    PhVideoDetail,
    PhVideoListItem,
)


VIDEO_URL_RE = re.compile(r"(?:^|[?&])viewkey=([^&#]+)")


def parse_profile_page(html: str, profile_url: str) -> PhProfile:
    soup = BeautifulSoup(html, "html.parser")
    username = _username_from_url(profile_url)
    display_name = (
        _first_text(soup, ["h1", ".username", ".modelName", "[class*='username']", "[class*='name']"])
        or _meta_content(soup, "og:title")
        or username
    )
    display_name = _clean_profile_title(display_name)
    avatar_url = _first_attr(
        soup,
        [
            "img.avatar",
            ".avatar img",
            "[class*='avatar'] img",
            "[class*='profile'] img",
            "meta[property='og:image']",
        ],
        ["src", "data-src", "content"],
        profile_url,
    )
    cover_url = _first_attr(
        soup,
        [
            "[class*='cover'] img",
            "[class*='banner'] img",
            "[style*='background-image']",
            "meta[property='og:image']",
        ],
        ["src", "data-src", "style", "content"],
        profile_url,
    )
    if cover_url and "background-image" in cover_url:
        cover_url = _url_from_style(cover_url, profile_url)
    bio = _first_text(soup, [".aboutMe", ".bio", "[class*='about']", "[class*='bio']", "[data-testid*='bio']"])
    links = _profile_links(soup, profile_url)
    stats = _profile_stats(soup)
    verified = bool(soup.select_one("[class*='verified'], [title*='Verified'], [alt*='Verified']"))

    return PhProfile(
        profile_url=profile_url,
        username=username,
        display_name=display_name,
        avatar_url=avatar_url,
        cover_url=cover_url,
        verified=verified,
        bio=bio,
        links=links,
        stats=stats,
    )


def parse_video_list_page(html: str, page_url: str) -> list[PhVideoListItem]:
    soup = BeautifulSoup(html, "html.parser")
    records: list[PhVideoListItem] = []
    seen: set[str] = set()

    for anchor in soup.select("a[href*='view_video.php'][href*='viewkey=']"):
        href = anchor.get("href")
        viewkey = extract_viewkey(href)
        if not viewkey or viewkey in seen:
            continue
        seen.add(viewkey)
        container = _video_container(anchor)
        url = urljoin(page_url, href or "")
        image = _first_node(container, ["img"]) if container else _first_node(anchor, ["img"])
        title = _video_title(anchor, container, image)
        thumbnail_url = _image_attr(image, ["data-src", "data-thumb_url", "data-mediumthumb", "src"], page_url)
        preview_url = _image_attr(image, ["data-preview", "data-mediabook", "data-video-preview"], page_url)
        mediabook = _first_existing_attr(image, ["data-mediabook", "data-mediabook-id"]) if image else None
        records.append(
            PhVideoListItem(
                viewkey=viewkey,
                url=url,
                title=title,
                video_id=_first_data_value(container, ["video-id", "videoid", "id"]),
                thumbnail_url=thumbnail_url,
                preview_url=preview_url,
                mediabook=mediabook,
                trailer_url=_image_attr(image, ["data-trailer", "data-trailer-url"], page_url) if image else None,
                duration=_first_text_from_node(container, [".duration", ".videoDuration", "[class*='duration']", ".time"]),
                published_at=_first_text_from_node(container, [".added", ".published", "[class*='date']", "time"]),
                source_page_url=page_url,
            )
        )
    return records


def parse_video_detail_page(
    html: str,
    page_url: str,
    evaluated: Optional[dict[str, Any]] = None,
    list_item: Optional[PhVideoListItem] = None,
) -> PhVideoDetail:
    soup = BeautifulSoup(html, "html.parser")
    evaluated = evaluated or {}
    ld_video = _find_ld_video(soup) or {}
    video_show = _coerce_dict(evaluated.get("video_show")) or _extract_js_assignment(html, "VIDEO_SHOW") or {}
    flashvars = _coerce_dict(evaluated.get("flashvars")) or _extract_first_flashvars(html) or {}
    player_video_id = _string_or_none(evaluated.get("player_video_id")) or _first_attr(
        soup,
        ["#player", "[data-video-id]"],
        ["data-video-id"],
        page_url,
        join_url=False,
    )

    viewkey = extract_viewkey(page_url) or (list_item.viewkey if list_item else None)
    if not viewkey:
        viewkey = _string_or_none(flashvars.get("viewkey") or flashvars.get("video_id") or player_video_id) or page_url

    title = (
        _string_or_none(ld_video.get("name"))
        or _string_or_none(video_show.get("videoTitle"))
        or _string_or_none(video_show.get("title"))
        or _first_text(soup, ["h1", ".title", "[class*='title']"])
        or (list_item.title if list_item else None)
    )
    original_title = _string_or_none(
        video_show.get("videoTitleOriginal")
        or video_show.get("originalTitle")
        or video_show.get("original_title")
    )
    thumbnail_urls = _as_string_list(ld_video.get("thumbnailUrl"))
    if list_item and list_item.thumbnail_url:
        thumbnail_urls.append(list_item.thumbnail_url)
    thumbnail_urls = _unique_strings(thumbnail_urls)

    detail = PhVideoDetail(
        viewkey=viewkey,
        url=page_url,
        title=title,
        video_id=_string_or_none(player_video_id or flashvars.get("video_id") or flashvars.get("videoId")),
        thumbnail_url=thumbnail_urls[0] if thumbnail_urls else (list_item.thumbnail_url if list_item else None),
        preview_url=(list_item.preview_url if list_item else None),
        mediabook=(list_item.mediabook if list_item else _string_or_none(flashvars.get("mediaBookId"))),
        trailer_url=(list_item.trailer_url if list_item else None)
        or _string_or_none(flashvars.get("trailer_url") or flashvars.get("trailerUrl") or flashvars.get("trailer")),
        duration=_string_or_none(ld_video.get("duration")) or (list_item.duration if list_item else None),
        published_at=_string_or_none(ld_video.get("uploadDate")) or (list_item.published_at if list_item else None),
        source_page_url=(list_item.source_page_url if list_item else None),
        original_title=original_title,
        description=_string_or_none(ld_video.get("description")) or _meta_content(soup, "description"),
        upload_date=_string_or_none(ld_video.get("uploadDate")),
        author=_extract_author(soup, page_url, ld_video),
        actors=_extract_people(soup, page_url, "Pornstar", ["/pornstar/", "/model/"]),
        categories=_extract_label_texts(soup, "Category", ["/categories/"]),
        tags=_extract_label_texts(soup, "Tag", ["/video/search?search=", "/tags/"]),
        rating=_extract_rating(soup),
        votes_up=_extract_int_by_selectors(soup, [".votesUp", ".votes-up", "[class*='votesUp']"]),
        votes_down=_extract_int_by_selectors(soup, [".votesDown", ".votes-down", "[class*='votesDown']"]),
        thumbnail_urls=thumbnail_urls,
        media_definitions=_extract_media_definitions(flashvars),
    )
    if detail.votes_up is not None or detail.votes_down is not None:
        detail.total_votes = (detail.votes_up or 0) + (detail.votes_down or 0)
    return detail


def parse_related_payload(payload: str, base_url: str) -> list[PhRelatedVideo]:
    stripped = payload.strip()
    if not stripped:
        return []
    parsed = _loads_json(stripped)
    if parsed is not None:
        return _related_from_json(parsed, base_url)
    return [
        PhRelatedVideo(
            viewkey=item.viewkey,
            video_id=item.video_id,
            title=item.title,
            url=item.url,
            thumbnail_url=item.thumbnail_url,
            duration=item.duration,
        )
        for item in parse_video_list_page(payload, base_url)
    ]


def extract_viewkey(url: Optional[str]) -> Optional[str]:
    if not url:
        return None
    match = VIDEO_URL_RE.search(url)
    if match:
        return match.group(1)
    parsed = urlparse(url)
    return parse_qs(parsed.query).get("viewkey", [None])[0]


def _username_from_url(profile_url: str) -> str:
    path = urlparse(profile_url).path.strip("/")
    if not path:
        return "profile"
    parts = [part for part in path.split("/") if part not in {"videos", "about"}]
    return parts[-1] if parts else "profile"


def _clean_profile_title(title: Optional[str]) -> Optional[str]:
    if not title:
        return None
    return re.sub(r"\s*-\s*Pornhub.*$", "", _space(title), flags=re.I)


def _profile_links(soup: BeautifulSoup, base_url: str) -> list[dict[str, str]]:
    links: list[dict[str, str]] = []
    seen: set[str] = set()
    for anchor in soup.select("a[href]"):
        href = anchor.get("href")
        if not href:
            continue
        absolute = urljoin(base_url, href)
        if absolute in seen:
            continue
        text = _space(anchor.get_text(" ", strip=True))
        if not text and "pornhub.com" in urlparse(absolute).netloc:
            continue
        seen.add(absolute)
        links.append({"title": text or absolute, "url": absolute})
        if len(links) >= 25:
            break
    return links


def _profile_stats(soup: BeautifulSoup) -> dict[str, Any]:
    stats: dict[str, Any] = {}
    text = " ".join(soup.stripped_strings)
    patterns = {
        "videos": r"([\d,.]+)\s+videos?",
        "subscribers": r"([\d,.]+)\s+subscribers?",
        "views": r"([\d,.]+)\s+views?",
        "followers": r"([\d,.]+)\s+followers?",
    }
    for key, pattern in patterns.items():
        match = re.search(pattern, text, flags=re.I)
        if match:
            stats[key] = _parse_int(match.group(1))
    return stats


def _video_container(anchor: Any) -> Any:
    current = anchor
    for _ in range(5):
        current = current.parent
        if current is None:
            return anchor.parent
        name = getattr(current, "name", "")
        classes = " ".join(current.get("class", [])) if hasattr(current, "get") else ""
        if name == "li" or "video" in classes.lower() or current.get("data-video-id"):
            return current
    return anchor.parent


def _person_container(anchor: Any) -> Any:
    current = anchor
    for _ in range(4):
        current = current.parent
        if current is None:
            return anchor.parent
        classes = " ".join(current.get("class", [])) if hasattr(current, "get") else ""
        if "user" in classes.lower() or "author" in classes.lower() or "model" in classes.lower():
            return current
    return anchor.parent


def _video_title(anchor: Any, container: Any, image: Any) -> Optional[str]:
    candidates = [
        anchor.get("title"),
        anchor.get("data-title"),
        _first_existing_attr(image, ["alt", "title"]) if image else None,
        _first_text_from_node(container, [".title", ".videoTitle", "[class*='title']"]),
        anchor.get_text(" ", strip=True),
    ]
    return _first_clean(candidates)


def _extract_author(soup: BeautifulSoup, base_url: str, ld_video: dict[str, Any]) -> Optional[PhPerson]:
    author = ld_video.get("author")
    if isinstance(author, dict):
        name = _string_or_none(author.get("name"))
        if name:
            return PhPerson(name=name, url=_string_or_none(author.get("url")))
    for selector in ["[data-label='User'] a", ".username a", ".userInfo a", "a[href*='/model/']"]:
        node = soup.select_one(selector)
        if not node:
            continue
        name = _space(node.get_text(" ", strip=True))
        href = node.get("href")
        if name:
            container = _person_container(node)
            image = _first_node(container, ["img"]) or _first_node(node, ["img"])
            return PhPerson(
                name=name,
                url=urljoin(base_url, href) if href else None,
                avatar_url=_image_attr(image, ["data-src", "src"], base_url) if image else None,
            )
    return None


def _extract_people(soup: BeautifulSoup, base_url: str, label: str, href_markers: list[str]) -> list[PhPerson]:
    people: list[PhPerson] = []
    seen: set[str] = set()
    selectors = [f"[data-label='{label}'] a"] + [f"a[href*='{marker}']" for marker in href_markers]
    for selector in selectors:
        for node in soup.select(selector):
            name = _space(node.get_text(" ", strip=True))
            if not name or name in seen:
                continue
            seen.add(name)
            href = node.get("href")
            image = node.select_one("img")
            people.append(
                PhPerson(
                    name=name,
                    url=urljoin(base_url, href) if href else None,
                    avatar_url=_image_attr(image, ["data-src", "src"], base_url) if image else None,
                )
            )
    return people


def _extract_label_texts(soup: BeautifulSoup, label: str, href_markers: list[str]) -> list[str]:
    values: list[str] = []
    selectors = [f"[data-label='{label}'] a"] + [f"a[href*='{marker}']" for marker in href_markers]
    for selector in selectors:
        for node in soup.select(selector):
            text = _space(node.get_text(" ", strip=True))
            if text:
                values.append(text)
    return _unique_strings(values)


def _extract_media_definitions(flashvars: dict[str, Any]) -> list[PhMediaDefinition]:
    media_definitions = flashvars.get("mediaDefinitions") or flashvars.get("media_definitions") or []
    if isinstance(media_definitions, str):
        media_definitions = _loads_json(media_definitions) or []
    if not isinstance(media_definitions, list):
        return []
    records: list[PhMediaDefinition] = []
    for item in media_definitions:
        if not isinstance(item, dict):
            continue
        records.append(
            PhMediaDefinition(
                quality=_string_or_none(item.get("quality") or item.get("qualityName")),
                format=_string_or_none(item.get("format")),
                video_url=_string_or_none(item.get("videoUrl") or item.get("video_url")),
                default_quality=bool(item.get("defaultQuality")) if "defaultQuality" in item else None,
                raw=dict(item),
            )
        )
    return records


def _related_from_json(payload: Any, base_url: str) -> list[PhRelatedVideo]:
    if isinstance(payload, dict):
        for key in ("videos", "related", "items", "data"):
            if isinstance(payload.get(key), list):
                return _related_from_json(payload[key], base_url)
        for key in ("html", "content"):
            if isinstance(payload.get(key), str):
                return parse_related_payload(payload[key], base_url)
        payload = [payload]
    if not isinstance(payload, list):
        return []

    related: list[PhRelatedVideo] = []
    for item in payload:
        if not isinstance(item, dict):
            continue
        url = _string_or_none(item.get("url") or item.get("link") or item.get("video_url"))
        if url:
            url = urljoin(base_url, url)
        related.append(
            PhRelatedVideo(
                viewkey=_string_or_none(item.get("viewkey") or item.get("vkey") or extract_viewkey(url)),
                video_id=_string_or_none(item.get("video_id") or item.get("id")),
                title=_string_or_none(item.get("title")),
                url=url,
                thumbnail_url=_string_or_none(
                    item.get("thumbnail")
                    or item.get("thumb")
                    or item.get("default_thumb")
                    or item.get("main_thumb")
                ),
                duration=_string_or_none(item.get("duration") or item.get("length")),
            )
        )
    return related


def _find_ld_video(soup: BeautifulSoup) -> Optional[dict[str, Any]]:
    for script in soup.select("script[type='application/ld+json']"):
        parsed = _loads_json(script.string or script.get_text("", strip=False))
        found = _find_video_object(parsed)
        if found:
            return found
    return None


def _find_video_object(value: Any) -> Optional[dict[str, Any]]:
    if isinstance(value, list):
        for item in value:
            found = _find_video_object(item)
            if found:
                return found
    if isinstance(value, dict):
        node_type = value.get("@type")
        if node_type == "VideoObject" or (isinstance(node_type, list) and "VideoObject" in node_type):
            return value
        graph = value.get("@graph")
        if graph:
            return _find_video_object(graph)
    return None


def _extract_js_assignment(html: str, name: str) -> Optional[dict[str, Any]]:
    match = re.search(r"(?:var\s+)?" + re.escape(name) + r"\s*=", html)
    if not match:
        return None
    raw = _extract_balanced_object(html, match.end())
    return _coerce_dict(_loads_json(raw)) if raw else None


def _extract_first_flashvars(html: str) -> Optional[dict[str, Any]]:
    match = re.search(r"(?:var\s+)?flashvars_\d+\s*=", html)
    if not match:
        return None
    raw = _extract_balanced_object(html, match.end())
    return _coerce_dict(_loads_json(raw)) if raw else None


def _extract_balanced_object(text: str, start_index: int) -> Optional[str]:
    index = start_index
    while index < len(text) and text[index].isspace():
        index += 1
    if index >= len(text) or text[index] != "{":
        return None
    depth = 0
    in_string: Optional[str] = None
    escaped = False
    for cursor in range(index, len(text)):
        char = text[cursor]
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == in_string:
                in_string = None
            continue
        if char in {"'", '"'}:
            in_string = char
            continue
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return text[index : cursor + 1]
    return None


def _extract_rating(soup: BeautifulSoup) -> Optional[float]:
    for selector in [".rating", "[class*='rating']", "[data-rating]"]:
        node = soup.select_one(selector)
        if not node:
            continue
        text = node.get("data-rating") or node.get_text(" ", strip=True)
        number = _parse_float(text)
        if number is not None:
            return number
    return None


def _extract_int_by_selectors(soup: BeautifulSoup, selectors: list[str]) -> Optional[int]:
    for selector in selectors:
        text = _first_text(soup, [selector])
        number = _parse_int(text)
        if number is not None:
            return number
    return None


def _first_text(soup: BeautifulSoup, selectors: list[str]) -> Optional[str]:
    for selector in selectors:
        node = soup.select_one(selector)
        if not node:
            continue
        text = _space(node.get_text(" ", strip=True))
        if text:
            return text
    return None


def _first_text_from_node(node: Any, selectors: list[str]) -> Optional[str]:
    if not node:
        return None
    for selector in selectors:
        selected = node.select_one(selector)
        if not selected:
            continue
        text = _space(selected.get_text(" ", strip=True))
        if text:
            return text
    return None


def _first_attr(
    soup: BeautifulSoup,
    selectors: list[str],
    attrs: list[str],
    base_url: str,
    join_url: bool = True,
) -> Optional[str]:
    for selector in selectors:
        node = soup.select_one(selector)
        if not node:
            continue
        value = _first_existing_attr(node, attrs)
        if not value:
            continue
        value = _space(value)
        return urljoin(base_url, value) if join_url and value and not value.startswith("data:") else value
    return None


def _first_node(node: Any, selectors: list[str]) -> Any:
    if not node:
        return None
    for selector in selectors:
        selected = node.select_one(selector)
        if selected:
            return selected
    return None


def _first_existing_attr(node: Any, attrs: list[str]) -> Optional[str]:
    if not node:
        return None
    for attr in attrs:
        value = node.get(attr)
        if value:
            return str(value)
    return None


def _first_data_value(node: Any, suffixes: list[str]) -> Optional[str]:
    if not node:
        return None
    for key, value in dict(getattr(node, "attrs", {})).items():
        normalized = str(key).lower().replace("_", "-")
        if not normalized.startswith("data-"):
            continue
        if any(normalized.endswith(suffix) for suffix in suffixes):
            return _string_or_none(value)
    return None


def _image_attr(node: Any, attrs: list[str], base_url: str) -> Optional[str]:
    value = _first_existing_attr(node, attrs)
    if not value:
        return None
    return urljoin(base_url, _space(value))


def _meta_content(soup: BeautifulSoup, name: str) -> Optional[str]:
    selectors = [f"meta[property='{name}']", f"meta[name='{name}']"]
    for selector in selectors:
        node = soup.select_one(selector)
        if node and node.get("content"):
            return _space(node.get("content"))
    return None


def _url_from_style(style: str, base_url: str) -> Optional[str]:
    match = re.search(r"url\((['\"]?)(.*?)\1\)", style)
    if not match:
        return None
    return urljoin(base_url, match.group(2))


def _first_clean(values: Iterable[Optional[str]]) -> Optional[str]:
    for value in values:
        cleaned = _string_or_none(value)
        if cleaned:
            return cleaned
    return None


def _unique_strings(values: Iterable[Optional[str]]) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for value in values:
        text = _string_or_none(value)
        if text and text not in seen:
            result.append(text)
            seen.add(text)
    return result


def _as_string_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [_space(str(item)) for item in value if item]
    return [_space(str(value))]


def _coerce_dict(value: Any) -> Optional[dict[str, Any]]:
    return value if isinstance(value, dict) else None


def _loads_json(value: str) -> Any:
    try:
        return json.loads(value)
    except (TypeError, json.JSONDecodeError):
        return None


def _string_or_none(value: Any) -> Optional[str]:
    if value is None:
        return None
    text = _space(str(value))
    return text or None


def _parse_int(value: Any) -> Optional[int]:
    if value is None:
        return None
    match = re.search(r"[\d,.]+", str(value))
    if not match:
        return None
    try:
        return int(match.group(0).replace(",", "").replace(".", ""))
    except ValueError:
        return None


def _parse_float(value: Any) -> Optional[float]:
    if value is None:
        return None
    match = re.search(r"\d+(?:[.,]\d+)?", str(value))
    if not match:
        return None
    try:
        return float(match.group(0).replace(",", "."))
    except ValueError:
        return None


def _space(value: str) -> str:
    return " ".join(str(value).split())
