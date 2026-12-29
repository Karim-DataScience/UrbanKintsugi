import csv

import pytest

from urbankintsugi.import_photos import import_photos
from urbankintsugi.retrieval import video_and_index

Image = pytest.importorskip("PIL.Image")


def photo(path, size=(400, 200), orientation=None):
    exif = Image.Exif()
    exif[0x010F], exif[0x0110] = "Marque", "Modele"
    exif[0x8769] = {0xA405: 26}
    exif[0x8825] = {1: "N"}  # GPS
    if orientation:
        exif[0x0112] = orientation
    Image.new("RGB", size, (10, 120, 200)).save(path, exif=exif)


def run(tmp_path, **changes):
    values = {"src": tmp_path / "src", "out": tmp_path / "frames", "lot": "burj", "author": "moi",
              "license_": "CC-BY-4.0", "manifest": tmp_path / "photos.csv", "max_side": 100}
    return import_photos(**{**values, **changes})


def test_import_resizes_rotates_keeps_focal_and_records_origin(tmp_path):
    (tmp_path / "src").mkdir()
    photo(tmp_path / "src" / "IMG_2.jpg", orientation=6)  # à tourner d'un quart de tour
    photo(tmp_path / "src" / "IMG_10.JPG")
    (tmp_path / "src" / "casse.jpg").write_bytes(b"pas une image")

    assert run(tmp_path) == {"importees": 2, "illisibles": 1, "sans_focale": 0, "avec_gps": 0}

    first = tmp_path / "frames" / "photo_burj_000000.jpg"
    with Image.open(first) as image:
        assert image.size == (50, 100)
        exif = image.getexif()
        assert exif.get_ifd(0x8769)[0xA405] == 26
        assert exif[0x0110] == "Modele"
        assert 0x8825 not in exif and 0x0112 not in exif
    with open(tmp_path / "photos.csv", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert [(r["image"], r["origine"], r["licence"]) for r in rows] == [
        ("photo_burj_000000.jpg", "IMG_2.jpg", "CC-BY-4.0"),
        ("photo_burj_000001.jpg", "IMG_10.JPG", "CC-BY-4.0")]
    assert video_and_index(first.name) == ("photo_burj", None)


def test_import_never_replaces_an_existing_lot(tmp_path):
    (tmp_path / "src").mkdir()
    photo(tmp_path / "src" / "a.jpg")
    run(tmp_path)
    content = (tmp_path / "frames" / "photo_burj_000000.jpg").read_bytes()
    for changes in ({}, {"lot": "a_b"}, {"author": " "}, {"license_": ""}):
        with pytest.raises(ValueError):
            run(tmp_path, **changes)
    assert (tmp_path / "frames" / "photo_burj_000000.jpg").read_bytes() == content


def test_heic_is_converted(tmp_path):
    pillow_heif = pytest.importorskip("pillow_heif")
    (tmp_path / "src").mkdir()
    pillow_heif.from_pillow(Image.new("RGB", (64, 48), (200, 30, 30))).save(
        tmp_path / "src" / "a.heic")
    assert run(tmp_path)["importees"] == 1
    assert (tmp_path / "frames" / "photo_burj_000000.jpg").is_file()


def test_gps_is_kept_apart_from_the_image(tmp_path):
    (tmp_path / "src").mkdir()
    exif = Image.Exif()
    exif[0x8825] = {1: "N", 2: (25.0, 7.0, 48.0), 3: "E", 4: (55.0, 7.0, 12.0), 17: 270.0}
    Image.new("RGB", (64, 48)).save(tmp_path / "src" / "a.jpg", exif=exif)

    assert run(tmp_path, geo=tmp_path / "geo" / "photos.csv")["avec_gps"] == 1

    with open(tmp_path / "geo" / "photos.csv", encoding="utf-8") as f:
        row = next(csv.DictReader(f))
    assert (float(row["latitude"]), float(row["longitude"]), float(row["cap"])) == (25.13, 55.12, 270)
    with Image.open(tmp_path / "frames" / row["image"]) as image:
        assert 0x8825 not in image.getexif()
