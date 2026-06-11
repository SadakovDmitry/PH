from __future__ import annotations

import time
from http.cookiejar import MozillaCookieJar
from pathlib import Path
from typing import Any, Optional
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from .parser import (
    parse_profile_page,
    parse_related_payload,
    parse_video_detail_page,
    parse_video_list_page,
)
from .schema import PageSnapshot, PhCollectionBundle, PhProfileResult, PhVideoDetail, PhVideoListItem


class PornhubScraper:
    def __init__(
        self,
        user_agent: str,
        headless: bool = True,
        timeout_ms: int = 30000,
        wait_ms: int = 1500,
        rate_limit_seconds: float = 2.0,
        cookies_path: Optional[str] = None,
        browser_channel: Optional[str] = None,
        browser_executable_path: Optional[str] = None,
    ) -> None:
        self.user_agent = user_agent
        self.headless = headless
        self.timeout_ms = timeout_ms
        self.wait_ms = wait_ms
        self.rate_limit_seconds = rate_limit_seconds
        self.cookies_path = cookies_path
        self.browser_channel = browser_channel
        self.browser_executable_path = browser_executable_path
        self._last_request_at = 0.0

    def collect_profiles(
        self,
        profile_urls: list[str],
        max_pages: int,
        max_videos: int,
        include_video_details: bool,
        include_related: bool,
        include_media_definitions: bool,
    ) -> PhCollectionBundle:
        try:
            from playwright.sync_api import sync_playwright
        except ImportError as error:
            raise RuntimeError(
                "Playwright is required for ph_profile sources. Install with "
                "`python3 -m pip install -e .` and run "
                "`python3 -m playwright install chromium`."
            ) from error

        bundle = PhCollectionBundle()
        with sync_playwright() as playwright:
            launch_options: dict[str, Any] = {"headless": self.headless}
            if self.browser_channel:
                launch_options["channel"] = self.browser_channel
            if self.browser_executable_path:
                launch_options["executable_path"] = self.browser_executable_path
            browser = playwright.chromium.launch(**launch_options)
            context = browser.new_context(user_agent=self.user_agent)
            self._add_cookies(context)
            page = context.new_page()
            try:
                for profile_url in profile_urls:
                    try:
                        bundle.profiles.append(
                            self._collect_one_profile(
                                page=page,
                                profile_url=profile_url,
                                max_pages=max_pages,
                                max_videos=max_videos,
                                include_video_details=include_video_details,
                                include_related=include_related,
                                include_media_definitions=include_media_definitions,
                            )
                        )
                    except Exception as error:
                        bundle.errors.append(f"{profile_url}: {error}")
                        if len(profile_urls) == 1:
                            raise
            finally:
                context.close()
                browser.close()
        return bundle

    def _collect_one_profile(
        self,
        page: Any,
        profile_url: str,
        max_pages: int,
        max_videos: int,
        include_video_details: bool,
        include_related: bool,
        include_media_definitions: bool,
    ) -> PhProfileResult:
        profile_snapshot = self._snapshot(page, profile_url)
        profile = parse_profile_page(profile_snapshot.html, profile_snapshot.final_url)
        list_pages, list_items = self._enumerate_profile_videos(
            page=page,
            profile_url=profile_snapshot.final_url,
            initial_snapshot=profile_snapshot,
            max_pages=max_pages,
            max_videos=max_videos,
        )
        result = PhProfileResult(profile=profile, list_pages=list_pages)
        for list_item in list_items[:max_videos]:
            try:
                if include_video_details:
                    detail_snapshot = self._snapshot(page, list_item.url)
                    detail = parse_video_detail_page(
                        detail_snapshot.html,
                        detail_snapshot.final_url,
                        evaluated=detail_snapshot.evaluated,
                        list_item=list_item,
                    )
                else:
                    detail = PhVideoDetail(**list_item.model_dump())
                if not include_media_definitions:
                    detail.media_definitions = []
                if include_related and detail.video_id:
                    detail.related_videos = self._fetch_related(page, detail.video_id, detail.url)
                result.videos.append(detail)
            except Exception as error:
                detail = PhVideoDetail(**list_item.model_dump(), extraction_errors=[str(error)])
                result.videos.append(detail)
                result.errors.append(f"{list_item.url}: {error}")
        return result

    def _enumerate_profile_videos(
        self,
        page: Any,
        profile_url: str,
        initial_snapshot: PageSnapshot,
        max_pages: int,
        max_videos: int,
    ) -> tuple[list[str], list[PhVideoListItem]]:
        pages: list[str] = []
        videos: list[PhVideoListItem] = []
        seen: set[str] = set()

        for base_url in _candidate_listing_urls(profile_url):
            found_on_base = False
            for page_index in range(1, max(1, max_pages) + 1):
                listing_url = base_url if page_index == 1 else _with_page_param(base_url, page_index)
                if page_index == 1 and _same_without_query(listing_url, initial_snapshot.final_url):
                    snapshot = initial_snapshot
                else:
                    snapshot = self._snapshot(page, listing_url)
                page_videos = parse_video_list_page(snapshot.html, snapshot.final_url)
                if not page_videos and page_index > 1:
                    break
                if page_videos:
                    pages.append(snapshot.final_url)
                    found_on_base = True
                for item in page_videos:
                    if item.viewkey in seen:
                        continue
                    seen.add(item.viewkey)
                    videos.append(item)
                    if len(videos) >= max_videos:
                        return pages, videos
            if found_on_base:
                break
        return pages, videos

    def _fetch_related(self, page: Any, video_id: str, video_url: str) -> list:
        parsed = urlparse(video_url)
        base_url = f"{parsed.scheme}://{parsed.netloc}"
        related_url = f"{base_url}/video/relateds?{urlencode({'ajax': 1, 'id': video_id})}"
        try:
            snapshot = self._snapshot(page, related_url, evaluate=False)
            body_text = ""
            try:
                body_text = page.locator("body").inner_text(timeout=2000)
            except Exception:
                body_text = ""
            return parse_related_payload(body_text or snapshot.html, related_url)
        except Exception:
            return []

    def _snapshot(self, page: Any, url: str, evaluate: bool = True) -> PageSnapshot:
        self._throttle()
        page.goto(url, wait_until="domcontentloaded", timeout=self.timeout_ms)
        try:
            page.wait_for_load_state("networkidle", timeout=min(self.timeout_ms, 10000))
        except Exception:
            pass
        if self.wait_ms > 0:
            page.wait_for_timeout(self.wait_ms)
        html = page.content()
        blocked_reason = _blocked_page_reason(html)
        if blocked_reason:
            raise RuntimeError(f"Blocked page response detected for {url}: {blocked_reason}")
        evaluated = self._evaluate_page(page) if evaluate else {}
        return PageSnapshot(
            url=url,
            final_url=page.url,
            html=html,
            evaluated=evaluated,
        )

    def _evaluate_page(self, page: Any) -> dict[str, Any]:
        try:
            return page.evaluate(
                """
                () => {
                  const clean = (value) => {
                    try { return JSON.parse(JSON.stringify(value)); }
                    catch (error) { return null; }
                  };
                  const flashvarsKey = Object.keys(window).find((key) => key.startsWith("flashvars_"));
                  const player = document.querySelector("#player, [data-video-id]");
                  return {
                    video_show: clean(window.VIDEO_SHOW || null),
                    flashvars: flashvarsKey ? clean(window[flashvarsKey]) : null,
                    flashvars_key: flashvarsKey || null,
                    player_video_id: player ? player.getAttribute("data-video-id") : null
                  };
                }
                """
            )
        except Exception as error:
            return {"evaluation_error": str(error)}

    def _add_cookies(self, context: Any) -> None:
        if not self.cookies_path:
            return
        cookie_path = Path(self.cookies_path)
        if not cookie_path.exists():
            return
        cookies = _load_netscape_cookies(cookie_path)
        if cookies:
            context.add_cookies(cookies)

    def _throttle(self) -> None:
        elapsed = time.monotonic() - self._last_request_at
        if elapsed < self.rate_limit_seconds:
            time.sleep(self.rate_limit_seconds - elapsed)
        self._last_request_at = time.monotonic()


def _candidate_listing_urls(profile_url: str) -> list[str]:
    normalized = profile_url.rstrip("/")
    if normalized.endswith("/videos"):
        return [normalized]
    return [normalized, f"{normalized}/videos"]


def _with_page_param(url: str, page: int) -> str:
    parsed = urlparse(url)
    query = dict(parse_qsl(parsed.query, keep_blank_values=True))
    query["page"] = str(page)
    return urlunparse(parsed._replace(query=urlencode(query)))


def _same_without_query(left: str, right: str) -> bool:
    left_parsed = urlparse(left)
    right_parsed = urlparse(right)
    return (
        left_parsed.scheme,
        left_parsed.netloc,
        left_parsed.path.rstrip("/"),
    ) == (
        right_parsed.scheme,
        right_parsed.netloc,
        right_parsed.path.rstrip("/"),
    )


def _load_netscape_cookies(path: Path) -> list[dict[str, Any]]:
    jar = MozillaCookieJar(str(path))
    try:
        jar.load(ignore_discard=True, ignore_expires=True)
    except Exception:
        return []
    cookies: list[dict[str, Any]] = []
    for cookie in jar:
        item: dict[str, Any] = {
            "name": cookie.name,
            "value": cookie.value,
            "domain": cookie.domain,
            "path": cookie.path or "/",
            "httpOnly": bool(getattr(cookie, "has_nonstandard_attr", lambda _name: False)("HttpOnly")),
            "secure": bool(cookie.secure),
        }
        if cookie.expires:
            item["expires"] = cookie.expires
        cookies.append(item)
    return cookies


def _blocked_page_reason(html: str) -> Optional[str]:
    normalized = " ".join(html.lower().split())
    if "сайт заблокирован" in normalized or "доступ запрещ" in normalized:
        return "site is blocked by network/provider response"
    if "access denied" in normalized or "this site is blocked" in normalized:
        return "access denied or site blocked response"
    return None
