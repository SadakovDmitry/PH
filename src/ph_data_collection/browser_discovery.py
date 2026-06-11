from __future__ import annotations

import json
from pathlib import Path


def discover_network_json(url: str, output_path: str, wait_ms: int = 5000, headless: bool = True) -> dict[str, object]:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as error:
        raise RuntimeError(
            "Playwright is not installed. Install the browser extra: "
            "python3 -m pip install '.[browser]' && python3 -m playwright install chromium"
        ) from error

    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    captured: list[dict[str, object]] = []

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=headless)
        page = browser.new_page()

        def on_response(response: object) -> None:
            content_type = response.headers.get("content-type", "")
            if "json" not in content_type.lower():
                return
            try:
                body = response.body()
            except Exception:
                return
            captured.append(
                {
                    "url": response.url,
                    "status": response.status,
                    "content_type": content_type,
                    "size_bytes": len(body),
                    "body_preview": body[:2000].decode("utf-8", errors="replace"),
                }
            )

        page.on("response", on_response)
        page.goto(url, wait_until="networkidle")
        page.wait_for_timeout(wait_ms)
        browser.close()

    output.write_text(json.dumps(captured, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"url": url, "output": str(output), "json_responses": len(captured)}
