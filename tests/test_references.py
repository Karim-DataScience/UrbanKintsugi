import csv
import io
import json

import pytest

from urbankintsugi.buildings import load_buildings
from urbankintsugi.references import mapillary, save, wikimedia

Image = pytest.importorskip("PIL.Image")
BUILDING = {"slug": "x", "name": "X", "lat": 25.0, "lon": 55.0}


def page(title, index, licence, mime="image/jpeg", coordinates=None):
    result = {"title": title, "index": index, "imageinfo": [{
        "mime": mime, "url": "http://full", "thumburl": "http://thumb",
        "descriptionurl": "http://page", "extmetadata": {
            "LicenseShortName": {"value": licence},
            "Artist": {"value": '<a href="#">Ana &amp; Bo</a>'}}}]}
    if coordinates:
        result["coordinates"] = [{"lat": coordinates[0], "lon": coordinates[1]}]
    return result


def test_wikimedia_keeps_free_licences_with_author_and_position():
    pages = [page("File:b.jpg", 2, "CC0"), page("File:a.jpg", 1, "CC BY-SA 4.0", coordinates=(1, 2)),
             page("File:c.jpg", 3, "CC BY-NC 2.0"), page("File:d.jpg", 4, "CC BY-ND 2.0"),
             page("File:e.tif", 5, "CC0", mime="image/tiff"), page("File:f.jpg", 6, "")]
    found = wikimedia(BUILDING, 10, lambda url: json.dumps({"query": {"pages": pages}}))
    assert [f["origin"] for f in found] == ["File:a.jpg", "File:b.jpg"]
    assert found[0]["author"] == "Ana & Bo" and found[0]["url"] == "http://thumb"
    assert found[0]["position"]["latitude"] == 1 and found[1]["position"] is None


def street(number, lat, lon, cap, **extra):
    return {"id": number, "thumb_2048_url": f"http://{number}", "compass_angle": cap,
            "geometry": {"coordinates": [lon, lat]}, "creator": {"username": "u"},
            "captured_at": number, **extra}


def test_mapillary_keeps_views_facing_the_building():
    south = 25.0 - 200 / 111_320  # 200 m au sud : le nord (0°) regarde le bâtiment
    data = [street(1, south, 55.0, 0), street(2, south, 55.0, 5),  # même endroit
            street(3, south, 55.0, 180), street(4, south, 55.0, 0, is_pano=True),
            street(5, 25.0 - 900 / 111_320, 55.0, 0)]
    calls = []

    def fetch(url, headers):
        calls.append((url, headers))
        return json.dumps({"data": data})

    found = mapillary(BUILDING, 10, 400, "SECRET", fetch)
    assert [f["origin"] for f in found] == ["2"]
    url, headers = calls[0]
    assert headers == {"Authorization": "OAuth SECRET"} and "SECRET" not in url


def test_save_writes_images_provenance_and_positions(tmp_path):
    jpeg = io.BytesIO()
    Image.new("RGB", (80, 60)).save(jpeg, "JPEG")
    item = {"origin": "File:a.jpg", "url": "ok", "page": "p", "licence": "CC0", "author": "a",
            "position": {"latitude": 1, "longitude": 2, "altitude": "", "cap": ""}}
    found = [{**item, "url": "broken"}, item, {**item, "position": None}]
    out = tmp_path / "x-wm"
    result = save(found, out, "ref-x-wm",
                  lambda url: jpeg.getvalue() if url == "ok" else b"pas une image", pause=0)
    assert result == {"images": 2, "avec_position": 1, "echecs": 1}
    assert sorted(p.name for p in out.glob("*.jpg")) == [
        "photo_ref-x-wm_000000.jpg", "photo_ref-x-wm_000001.jpg"]
    with open(out / "sources.csv", encoding="utf-8") as f:
        assert [r["licence"] for r in csv.DictReader(f)] == ["CC0", "CC0"]


def test_shipped_building_list_is_valid():
    from pathlib import Path

    buildings = load_buildings(Path(__file__).parents[1] / "buildings.yaml")
    assert len({b["slug"] for b in buildings}) == len(buildings)
