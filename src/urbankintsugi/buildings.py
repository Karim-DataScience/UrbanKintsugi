"""Liste des bâtiments connus (buildings.yaml)."""
from pathlib import Path

import yaml


def load_buildings(path: Path) -> list[dict]:
    if not path.is_file():
        raise ValueError(f"liste des bâtiments introuvable : {path}")
    buildings = yaml.safe_load(path.read_text(encoding="utf-8-sig")) or []
    required = {"slug", "name", "lat", "lon"}
    if not buildings or any(required - set(b) for b in buildings):
        raise ValueError(f"{path} : chaque bâtiment doit avoir slug, name, lat et lon")
    return buildings
