"""Shared manuscript validation, template resolution and Web catalog generation."""
from pathlib import Path
import argparse
import json
import re

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "templates/web-preview.json"
PREVIEW = ROOT / "preview-templates.js"

def load_registry():
    data = json.loads(REGISTRY.read_text(encoding="utf-8"))
    for key, definition in data["templates"].items():
        fields = [name for side in ("left", "right") for name, _ in definition[side]]
        if len(fields) != len(set(fields)) or not definition["left"] or not definition["right"]:
            raise ValueError(f"Invalid template layout: {key}")
        if not set(definition["required"]) <= set(fields):
            raise ValueError(f"Invalid required fields: {key}")
    if any(key not in data["templates"] for key in data["books"].values()):
        raise ValueError("Unknown book template mapping")
    return data

def present(item, field):
    return isinstance(item.get(field), str) and bool(item[field].strip())

def resolve_template(book, registry):
    key = (book.get("template") or registry["books"].get(book["id"])
           or book.get("editorial", {}).get("suggested_format")
           or ("tier" if book.get("schema_version") == 1 else "practical"))
    if key not in registry["templates"]:
        raise ValueError(f"{book['id']}: unknown template {key}")
    definition = registry["templates"][key]
    def complete(item):
        return (all(present(item, k) for k in definition["required"])
                and all(any(present(item, k) for k, _ in definition[side])
                        for side in ("left", "right")))
    if all(complete(item) for item in book["items"]):
        return key
    if all(present(item, "scene") and present(item, "explanation") for item in book["items"]):
        return "practical"
    raise ValueError(f"{book['id']}: incomplete fields for template {key}")

