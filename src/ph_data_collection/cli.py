from __future__ import annotations

import argparse
import json
from typing import Optional

from .collector import DataCollector
from .config import load_config
from .browser_discovery import discover_network_json
from .http_client import HttpClient
from .site_probe import probe_site
from .storage import CollectionStore


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="ph-data-collection")
    parser.add_argument("--config", default="configs/data_sources.example.json", help="Path to JSON config.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    collect_parser = subparsers.add_parser("collect", help="Fetch and normalize records from enabled sources.")
    collect_parser.add_argument("--source", action="append", help="Collect only the given source id. Can be repeated.")

    subparsers.add_parser("init-db", help="Create or migrate local SQLite tables.")

    runs_parser = subparsers.add_parser("runs", help="Show recent collection runs.")
    runs_parser.add_argument("--limit", type=int, default=20)

    export_parser = subparsers.add_parser("export-jsonl", help="Export normalized records to JSON Lines.")
    export_parser.add_argument("--output", default="data/exports/records.jsonl")

    probe_parser = subparsers.add_parser("probe-site", help="Inspect static page signals.")
    probe_parser.add_argument("url")

    browser_parser = subparsers.add_parser("discover-browser", help="Capture JSON network responses with Playwright.")
    browser_parser.add_argument("url")
    browser_parser.add_argument("--output", default="data/research/browser_network.json")
    browser_parser.add_argument("--wait-ms", type=int, default=5000)
    browser_parser.add_argument("--headed", action="store_true")

    args = parser.parse_args(argv)
    config = load_config(args.config)

    if args.command == "init-db":
        collector = DataCollector(config)
        try:
            collector.initialize()
        finally:
            collector.close()
        print(json.dumps({"status": "ok", "database_path": config.database_path}, ensure_ascii=False))
        return 0

    if args.command == "collect":
        collector = DataCollector(config)
        try:
            summaries = collector.collect(set(args.source) if args.source else None)
        finally:
            collector.close()
        print(json.dumps(summaries, ensure_ascii=False, indent=2, sort_keys=True))
        return 0

    if args.command == "runs":
        store = CollectionStore(config.database_path)
        try:
            store.initialize()
            rows = [dict(row) for row in store.list_runs(args.limit)]
        finally:
            store.close()
        print(json.dumps(rows, ensure_ascii=False, indent=2, sort_keys=True))
        return 0

    if args.command == "export-jsonl":
        store = CollectionStore(config.database_path)
        try:
            store.initialize()
            count = store.export_records(args.output)
        finally:
            store.close()
        print(json.dumps({"status": "ok", "output": args.output, "count": count}, ensure_ascii=False))
        return 0

    if args.command == "probe-site":
        client = HttpClient(config.user_agent)
        try:
            report = probe_site(args.url, client)
        finally:
            client.close()
        print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
        return 0

    if args.command == "discover-browser":
        report = discover_network_json(
            args.url,
            output_path=args.output,
            wait_ms=args.wait_ms,
            headless=not args.headed,
        )
        print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
        return 0

    return 1
