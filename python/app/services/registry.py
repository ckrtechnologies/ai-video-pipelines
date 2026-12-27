from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from typing import Any

PIPELINES_DIR = Path(__file__).resolve().parent.parent.parent / "pipelines"


def list_pipelines() -> list[dict[str, Any]]:
    """Discovers every pluggable pipeline via python/pipelines/*/manifest.json."""
    items: list[dict[str, Any]] = []
    if not PIPELINES_DIR.exists():
        return items
    for manifest_path in sorted(PIPELINES_DIR.glob("*/manifest.json")):
        try:
            data = json.loads(manifest_path.read_text(encoding="utf-8"))
            items.append(data)
        except Exception:
            continue
    return items


def load_pipeline_adapter(pipeline_id: str) -> tuple[dict[str, Any], Any]:
    """Loads (manifest, adapter_module) for the requested pipeline_id."""
    pdir = PIPELINES_DIR / pipeline_id
    manifest_path = pdir / "manifest.json"
    adapter_path = pdir / "adapter.py"
    if not manifest_path.exists() or not adapter_path.exists():
        raise KeyError(f"Unknown pipeline '{pipeline_id}'")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    spec = importlib.util.spec_from_file_location(f"pipeline_adapter_{pipeline_id}", adapter_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Failed to load adapter for '{pipeline_id}'")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return manifest, mod
