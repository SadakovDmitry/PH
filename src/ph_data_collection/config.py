from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Optional, Union

from .models import AppConfig, SourceConfig


def load_config(path: Union[str, Path]) -> AppConfig:
    config_path = Path(path)
    with config_path.open("r", encoding="utf-8") as handle:
        raw = json.load(handle)

    base_dir = config_path.parent.parent
    sources = []
    for item in raw.get("sources", []):
        known_keys = {"id", "type", "enabled"}
        options = {key: value for key, value in item.items() if key not in known_keys}
        sources.append(
            SourceConfig.model_validate(
                {
                    "id": item["id"],
                    "type": item["type"],
                    "enabled": item.get("enabled", True),
                    "options": options,
                }
            )
        )

    return AppConfig.model_validate(
        {
            "database_path": _resolve_path(base_dir, raw.get("database_path", "data/ph_collection.sqlite3")),
            "raw_dir": _resolve_path(base_dir, raw.get("raw_dir", "data/raw")),
            "user_agent": raw.get("user_agent", "PHDataCollector/0.1"),
            "sources": sources,
        }
    )


def _resolve_path(base_dir: Path, value: str) -> str:
    path = Path(value)
    if path.is_absolute():
        return str(path)
    return str((base_dir / path).resolve())


def get_by_path(payload: Any, path: Optional[str], default: Any = None) -> Any:
    if not path or path == ".":
        return payload

    current = payload
    for part in path.split("."):
        if isinstance(current, dict):
            current = current.get(part, default)
        elif isinstance(current, list) and part.isdigit():
            index = int(part)
            current = current[index] if index < len(current) else default
        else:
            return default
    return current
