from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Optional
from urllib.parse import urlparse

import httpx


@dataclass
class HttpResponse:
    body: bytes
    content_type: str
    status: int
    final_url: str


class HttpClient:
    def __init__(self, user_agent: str, timeout_seconds: int = 30) -> None:
        self.user_agent = user_agent
        self.timeout_seconds = timeout_seconds
        self._last_request_at: dict[str, float] = {}
        self._client = httpx.Client(
            http2=True,
            follow_redirects=True,
            timeout=httpx.Timeout(timeout_seconds),
            limits=httpx.Limits(max_connections=20, max_keepalive_connections=10),
            headers={"User-Agent": user_agent},
        )

    def close(self) -> None:
        self._client.close()

    def get(
        self,
        url: str,
        headers: Optional[dict[str, str]] = None,
        rate_limit_seconds: float = 1.0,
        retries: int = 2,
    ) -> HttpResponse:
        host = urlparse(url).netloc
        elapsed = time.monotonic() - self._last_request_at.get(host, 0)
        if elapsed < rate_limit_seconds:
            time.sleep(rate_limit_seconds - elapsed)

        last_error: Optional[Exception] = None
        for attempt in range(retries + 1):
            try:
                response = self._client.get(url, headers=headers)
                self._last_request_at[host] = time.monotonic()
                response.raise_for_status()
                return HttpResponse(
                    body=response.content,
                    content_type=response.headers.get("content-type", "application/octet-stream"),
                    status=response.status_code,
                    final_url=str(response.url),
                )
            except (httpx.HTTPError, TimeoutError) as error:
                last_error = error
                if attempt < retries:
                    time.sleep(2**attempt)

        raise RuntimeError(f"Failed to fetch {url}: {last_error}")
