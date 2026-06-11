# PH

This repository currently contains a research-grade data collection block for the PH project.

The block uses `httpx`, `pydantic`, BeautifulSoup, Playwright, `yt-dlp`, SQLite, JSON configuration, raw file snapshots, and optional download asset tracking.

## Quick Start

```bash
PYTHONPATH=src python3 -m ph_data_collection --config configs/data_sources.example.json init-db
PYTHONPATH=src python3 -m ph_data_collection --config configs/data_sources.example.json collect
PYTHONPATH=src python3 -m ph_data_collection --config configs/data_sources.example.json runs
PYTHONPATH=src python3 -m ph_data_collection --config configs/data_sources.example.json export-jsonl --output data/exports/records.jsonl
PYTHONPATH=src python3 -m ph_data_collection --config configs/data_sources.example.json probe-site https://example.com/
```

The enabled sample source reads `data/sample_sources.csv`, writes raw snapshots to `data/raw/`, stores normalized records in `data/ph_collection.sqlite3`, and exports JSON Lines to `data/exports/records.jsonl`.

## Source Types

- `csv_file`: reads local CSV files with `field_map` mapping.
- `http_json`: fetches JSON over HTTP, selects records with a dot path such as `items`.
- `http_html_links`: fetches an HTML page and extracts links as starter records.
- `http_html_css`: fetches HTML and extracts records with CSS selectors.
- `http_sitemap`: fetches and normalizes sitemap URLs.
- `ph_profile`: opens PH profile/model URLs with Playwright, collects profile metadata, video lists, video detail pages, related videos, media definitions, and optional downloads through `yt-dlp`.

HTTP sources support rate limiting, retries, and custom headers. The collector does not enforce `robots.txt` checks.

## PH Profile Collection

Configure a disabled `ph_profile` source in `configs/data_sources.example.json`, then enable it after replacing the placeholder profile URL. The source supports `profile_urls`, `max_pages`, `max_videos`, `cookies_path`, `download_enabled`, `download_dir`, and `download_quality`.

```bash
python3 -m pip install -e .
python3 -m playwright install chromium
PYTHONPATH=src python3 -m ph_data_collection --config configs/data_sources.example.json collect --source ph_profile_example
```

On macOS system Python 3.9, newest `yt-dlp` builds may require Python 3.10+. The project requirements include a Python 3.9-compatible `yt-dlp` pin, so `python3 -m pip install -e .` should still work. The cleaner long-term option is using Python 3.10+.

When downloads are enabled, files are stored under `data/downloads/<source_id>/<viewkey>/`, and their status is tracked in the `download_assets` SQLite table. Existing downloaded files are skipped.

To check which rows from `docs/useful-repositories.md` are currently covered by parsers/storage/download logic, run:

```bash
PYTHONPATH=src python3 -m unittest tests.test_ph_table_coverage -v
```

The coverage tests are intentionally one test per table row. Skipped tests mark data areas that are still future scope.

For a real-data smoke test against one profile/model URL:

```bash
python3 -m pip install -e .
python3 -m playwright install chromium
PH_LIVE_PROFILE_URL='https://www.pornhub.com/model/example' \
PYTHONPATH=src python3 -m unittest tests.test_ph_live_integration -v
```

Useful live-test knobs:

- `PH_LIVE_MAX_PAGES=1`
- `PH_LIVE_MAX_VIDEOS=1`
- `PH_LIVE_COOKIES_PATH=data/private/cookies.txt`
- `PH_LIVE_HEADED=1`
- `PH_LIVE_BROWSER_CHANNEL=chrome`
- `PH_LIVE_BROWSER_EXECUTABLE_PATH='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'`
- `PH_LIVE_DOWNLOAD=1`
- `PH_LIVE_DOWNLOAD_QUALITY='best[height<=720]/best'`

Start without `PH_LIVE_DOWNLOAD=1`; that validates parsing real profile/video data before writing large media files.
If `python3 -m playwright install chromium` fails because of local certificate issues, use `PH_LIVE_BROWSER_CHANNEL=chrome` with an already installed Google Chrome.

## Optional Tooling

```bash
python3 -m pip install -e '.[crawler,fast-html,analytics,dev]'
python3 -m playwright install chromium
```

Use Playwright discovery for JavaScript-heavy pages:

```bash
ph-data-collection --config configs/data_sources.example.json discover-browser https://example.com/ --output data/research/browser_network.json
```
# PH
