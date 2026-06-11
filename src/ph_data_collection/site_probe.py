from __future__ import annotations

from typing import Optional

from bs4 import BeautifulSoup

from .http_client import HttpClient


def probe_site(url: str, client: HttpClient) -> dict[str, object]:
    result: dict[str, object] = {
        "url": url,
        "page": {},
    }

    try:
        response = client.get(url, retries=1)
        soup = BeautifulSoup(response.body, "html.parser")
        result["page"] = {
            "status": response.status,
            "content_type": response.content_type,
            "title": _text_or_none(soup.select_one("title")),
            "canonical": _attr_or_none(soup.select_one('link[rel="canonical"]'), "href"),
            "links_count": len(soup.select("a[href]")),
            "script_src_count": len(soup.select("script[src]")),
            "json_ld_count": len(soup.select('script[type="application/ld+json"]')),
            "forms_count": len(soup.select("form")),
            "meta_description": _attr_or_none(soup.select_one('meta[name="description"]'), "content"),
        }
    except Exception as error:
        result["page"] = {"error": str(error)}

    return result


def _text_or_none(node: object) -> Optional[str]:
    if node is None:
        return None
    return node.get_text(" ", strip=True) or None


def _attr_or_none(node: object, attribute: str) -> Optional[str]:
    if node is None:
        return None
    value = node.get(attribute)
    return str(value).strip() if value else None
