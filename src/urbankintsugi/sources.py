"""Manifeste des vidéos : aucune vidéo n'est traitée sans provenance ni licence."""
from pathlib import Path

import yaml

REQUIRED = ("file", "url", "author", "license")


def load_sources(manifest: Path) -> list[dict]:
    entries = (yaml.safe_load(manifest.read_text(encoding="utf-8")) or {}).get("videos") or []
    for i, entry in enumerate(entries):
        missing = [k for k in REQUIRED if not entry.get(k)]
        if missing:
            raise ValueError(f"vidéo n°{i + 1} : champs manquants {missing}")
    return entries
