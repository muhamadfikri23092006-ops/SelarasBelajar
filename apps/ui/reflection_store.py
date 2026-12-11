from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def reflections_store_path() -> Path:
    return Path("data/reflections_history.json")


def load_reflections() -> list[dict[str, Any]]:
    path = reflections_store_path()
    if not path.exists():
        return []
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        return [item for item in raw if isinstance(item, dict)] if isinstance(raw, list) else []
    except Exception:
        return []


def save_reflections(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    path = reflections_store_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    cleaned = [item for item in items if isinstance(item, dict)]
    path.write_text(json.dumps(cleaned, ensure_ascii=False, indent=2), encoding="utf-8")
    return cleaned


def add_reflection(entry: dict[str, Any], current: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    items = list(current if current is not None else load_reflections())
    items.insert(0, entry)
    return save_reflections(items)


def delete_reflection_at(index: int, current: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    items = list(current if current is not None else load_reflections())
    if 0 <= index < len(items):
        items.pop(index)
    return save_reflections(items)
