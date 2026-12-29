"""Télécharge des photos de référence d'un bâtiment, avec auteur, licence et position.

Wikimedia Commons : recherche par nom. Mapillary : photos de rue autour du bâtiment et tournées
vers lui (jeton gratuit dans la variable d'environnement MAPILLARY_TOKEN).
"""
import argparse
import csv
import html
import json
import math
import os
import re
import tempfile
import time
from datetime import date
from pathlib import Path
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from .buildings import load_buildings
from .import_photos import FIELDS, append_geo, to_jpeg
from .outputs import check_output, reset_output

USER_AGENT = "UrbanKintsugi/0.1 (https://github.com/Karim-DataScience/UrbanKintsugi)"
COMMONS = "https://commons.wikimedia.org/w/api.php"
MAPILLARY = "https://graph.mapillary.com/images"
FREE = re.compile(r"(cc0|cc[- ]by(?![- ]n[cd])|public domain)(?!.*\b(nc|nd)\b)", re.IGNORECASE)


def download(url: str, headers: dict | None = None) -> bytes:
    request = Request(url, headers={"User-Agent": USER_AGENT, **(headers or {})})
    with urlopen(request, timeout=60) as response:
        return response.read()


def clean_text(value: str) -> str:
    """Les champs de Commons contiennent du HTML."""
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", value)).split())


def wikimedia(building: dict, limit: int, fetch=download) -> list[dict]:
    params = {"action": "query", "format": "json", "formatversion": "2",
              "generator": "search", "gsrnamespace": "6", "gsrlimit": str(min(limit * 2, 50)),
              "gsrsearch": f'"{building["name"]}" filetype:bitmap',
              "prop": "imageinfo|coordinates", "colimit": "max",
              "iiprop": "url|extmetadata|mime", "iiurlwidth": "1920"}
    pages, more = {}, {}
    while True:  # Commons peut répondre en plusieurs fois
        answer = json.loads(fetch(f"{COMMONS}?{urlencode({**params, **more})}"))
        if "error" in answer:
            raise ValueError(f"Wikimedia : {answer['error'].get('info', answer['error'])}")
        for page in answer.get("query", {}).get("pages", []):
            pages.setdefault(page["title"], {}).update(page)
        more = answer.get("continue", {})
        if not more or "gsroffset" in more:  # pas de deuxième page de recherche
            break

    found = []
    for page in sorted(pages.values(), key=lambda p: p.get("index", 0)):
        info = (page.get("imageinfo") or [{}])[0]
        meta = {k: str(v.get("value", "")) for k, v in info.get("extmetadata", {}).items()}
        licence = clean_text(meta.get("LicenseShortName", ""))
        if info.get("mime") not in {"image/jpeg", "image/png"} or not FREE.match(licence):
            continue
        position = None
        if page.get("coordinates"):
            point = page["coordinates"][0]
            position = {"latitude": point["lat"], "longitude": point["lon"],
                        "altitude": "", "cap": ""}
        found.append({"origin": page["title"], "url": info.get("thumburl") or info["url"],
                      "page": info.get("descriptionurl", ""), "licence": licence,
                      "author": clean_text(meta.get("Artist", "")) or "voir la page",
                      "position": position})
    return found[:limit]


def metres(lat1, lon1, lat2, lon2) -> tuple[float, float]:
    """(distance en mètres, direction en degrés depuis le nord) du point 1 vers le point 2."""
    north = (lat2 - lat1) * 111_320
    east = (lon2 - lon1) * 111_320 * math.cos(math.radians(lat1))
    return math.hypot(north, east), math.degrees(math.atan2(east, north)) % 360


def select_street_views(images, building, radius, limit, angle=50) -> list[dict]:
    """Photos non panoramiques, tournées vers le bâtiment, et pas deux au même endroit."""
    cells = {}
    for image in images:
        geometry = image.get("computed_geometry") or image.get("geometry")
        cap = image.get("computed_compass_angle", image.get("compass_angle"))
        if image.get("is_pano") or not geometry or cap is None or "thumb_2048_url" not in image:
            continue
        lon, lat = geometry["coordinates"]
        distance, bearing = metres(lat, lon, building["lat"], building["lon"])
        if distance > radius or abs((cap - bearing + 180) % 360 - 180) > angle:
            continue
        # une photo par case de 25 m autour du bâtiment ; la plus récente gagne
        cell = (round(distance / 25), round(bearing / max(math.degrees(25 / max(distance, 25)), 1)))
        best = cells.get(cell)
        if best is None or image.get("captured_at", 0) > best[0].get("captured_at", 0):
            cells[cell] = (image, lat, lon, cap, bearing)
    kept = sorted(cells.values(), key=lambda item: item[4])  # tout le tour du bâtiment
    if len(kept) > limit:
        kept = [kept[int(i * len(kept) / limit)] for i in range(limit)]
    return [{"origin": str(image["id"]), "url": image["thumb_2048_url"],
             "page": f"https://www.mapillary.com/app/?pKey={image['id']}",
             "licence": "CC BY-SA 4.0",
             "author": image.get("creator", {}).get("username", "Mapillary"),
             "position": {"latitude": lat, "longitude": lon, "altitude": "", "cap": cap}}
            for image, lat, lon, cap, _ in kept]


def mapillary(building: dict, limit: int, radius: float, token: str, fetch=download) -> list[dict]:
    dlat = radius / 111_320
    dlon = dlat / math.cos(math.radians(building["lat"]))
    box = (building["lon"] - dlon, building["lat"] - dlat,
           building["lon"] + dlon, building["lat"] + dlat)
    params = {"bbox": ",".join(f"{v:.6f}" for v in box), "limit": "2000",
              "fields": "id,thumb_2048_url,computed_geometry,geometry,compass_angle,"
                        "computed_compass_angle,captured_at,creator,is_pano"}
    answer = json.loads(fetch(f"{MAPILLARY}?{urlencode(params)}",
                              {"Authorization": f"OAuth {token}"}))
    return select_street_views(answer.get("data", []), building, radius, limit)


def save(found: list[dict], out: Path, lot: str, fetch=download, pause=0.5) -> dict[str, int]:
    """Écrit les images, sources.csv (provenance) et geo.csv (positions) dans `out`."""
    reset_output(out, [], "references")
    result = {"images": 0, "avec_position": 0, "echecs": 0}
    with open(out / "sources.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(FIELDS)
        for item in found:
            name = f"photo_{lot}_{result['images']:06d}.jpg"
            try:
                with tempfile.TemporaryDirectory() as folder:
                    raw = Path(folder) / "image"
                    raw.write_bytes(fetch(item["url"]))  # sans jeton : serveur d'images
                    to_jpeg(raw, out / name, 1600)
            except (OSError, SyntaxError, URLError) as error:
                (out / name).unlink(missing_ok=True)
                print(f"échec, ignorée : {item['origin']} ({error})")
                result["echecs"] += 1
                continue
            writer.writerow([name, item["origin"], item["author"], item["licence"], item["page"],
                             date.today().isoformat()])
            f.flush()
            if item["position"]:
                append_geo(out / "geo.csv", name, item["position"])
                result["avec_position"] += 1
            result["images"] += 1
            time.sleep(pause)
    return result


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("batiment", help="slug de buildings.yaml, par exemple atlantis")
    p.add_argument("--source", choices=["wikimedia", "mapillary"], default="wikimedia")
    p.add_argument("--max", type=int, default=30, help="nombre de photos (Wikimedia : 50 au plus)")
    p.add_argument("--rayon", type=float, default=400, help="Mapillary : distance en mètres")
    p.add_argument("--out", type=Path, help="par défaut : data/references/<slug>-<source>")
    p.add_argument("--batiments", type=Path, default=Path("buildings.yaml"))
    args = p.parse_args()
    short = {"wikimedia": "wm", "mapillary": "mly"}[args.source]
    out = args.out or Path("data/references") / f"{args.batiment}-{short}"
    try:
        buildings = {b["slug"]: b for b in load_buildings(args.batiments)}
        if args.batiment not in buildings:
            raise ValueError(f"bâtiment inconnu ; choisir parmi : {', '.join(buildings)}")
        if not 1 <= args.max or not 0 < args.rayon <= 2000:
            raise ValueError("--max doit être positif et --rayon entre 1 et 2000")
        check_output(out, [], "references")
        building = buildings[args.batiment]
        if args.source == "wikimedia":
            found = wikimedia(building, args.max)
        else:
            token = os.environ.get("MAPILLARY_TOKEN", "").strip()
            if not token:
                raise ValueError("définir d'abord la variable d'environnement MAPILLARY_TOKEN")
            found = mapillary(building, args.max, args.rayon, token)
        if not found:  # ne pas effacer un résultat précédent pour rien
            raise ValueError("aucune photo trouvée")
        result = save(found, out, f"ref-{args.batiment}-{short}")
    except URLError as error:
        p.error(f"connexion impossible : {error}")
    except ValueError as error:
        p.error(str(error))
    print(f"{result['images']} photos dans {out}, {result['avec_position']} avec position, "
          f"{result['echecs']} échecs")
    print(f"Provenance : {out / 'sources.csv'}")


if __name__ == "__main__":
    main()
