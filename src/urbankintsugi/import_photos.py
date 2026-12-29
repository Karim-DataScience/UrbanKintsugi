"""Ajoute des photos aux images : JPG redimensionnés, focale conservée, provenance notée."""
import argparse
import csv
import io
import re
from datetime import date
from pathlib import Path

from .poses import natural_key

EXTENSIONS = {".jpg", ".jpeg", ".png", ".heic", ".heif"}
FIELDS = ["image", "origine", "auteur", "licence", "url", "date_import"]
GEO_FIELDS = ["image", "latitude", "longitude", "altitude", "cap"]
# Balises EXIF recopiées : ce que COLMAP utilise pour la focale. Ni GPS ni numéro de série.
MAKE, MODEL, EXIF_IFD, FOCAL, FOCAL_35MM = 0x010F, 0x0110, 0x8769, 0x920A, 0xA405


def read_gps(path: Path) -> dict | None:
    """Position de l'appareil (degrés décimaux), altitude et cap si présents ; sinon None."""
    from PIL import Image

    with Image.open(path) as source:
        gps = source.getexif().get_ifd(0x8825)
    try:
        latitude, longitude = (
            (-1 if gps.get(ref) in ("S", "W") else 1)
            * sum(float(v) / 60 ** i for i, v in enumerate(gps[tag]))
            for ref, tag in ((1, 2), (3, 4)))
        altitude = float(gps[6]) * (-1 if gps.get(5) in (1, b"\x01") else 1) if 6 in gps else ""
        cap = float(gps[17]) if 17 in gps else ""
    except (KeyError, TypeError, ValueError, ZeroDivisionError):
        return None
    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180) or latitude == longitude == 0:
        return None
    return {"latitude": round(latitude, 7), "longitude": round(longitude, 7),
            "altitude": altitude, "cap": cap}


def append_geo(path: Path, image: str, position: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    new = not path.is_file()
    with open(path, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, GEO_FIELDS)
        if new:
            writer.writeheader()
        writer.writerow({"image": image, **position})


def to_jpeg(path: Path, target: Path, max_side: int) -> bool:
    """Retourne True si la focale était connue."""
    from PIL import Image, ImageCms, ImageOps

    with Image.open(path) as source:
        exif = source.getexif()
        details = exif.get_ifd(EXIF_IFD)
        kept = Image.Exif()
        for tag in (MAKE, MODEL):
            if tag in exif:
                kept[tag] = exif[tag]
        focal = {tag: details[tag] for tag in (FOCAL, FOCAL_35MM) if details.get(tag)}
        if focal:
            kept[EXIF_IFD] = focal
        profile = source.info.get("icc_profile")
        image = ImageOps.exif_transpose(source).convert("RGB")
    if profile:  # les téléphones récents n'enregistrent pas en sRGB, contrairement aux vidéos
        try:
            image = ImageCms.profileToProfile(
                image, ImageCms.ImageCmsProfile(io.BytesIO(profile)),
                ImageCms.createProfile("sRGB"), outputMode="RGB")
        except ImageCms.PyCMSError:
            print(f"profil de couleur ignoré : {path.name}")
    image.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    image.info.pop("icc_profile", None)
    image.save(target, quality=95, exif=kept)
    return bool(focal)


def import_photos(src: Path, out: Path, lot: str, author: str, license_: str, url: str = "",
                  manifest: Path = Path("sources_photos.csv"), max_side=1600,
                  geo: Path | None = None) -> dict[str, int]:
    """Écrit out/photo_<lot>_000000.jpg, ... ; n'efface et ne remplace aucun fichier."""
    if not re.fullmatch(r"[A-Za-z0-9-]+", lot):
        raise ValueError("le nom de lot ne doit contenir que des lettres, des chiffres et des -")
    if not author.strip() or not license_.strip():
        raise ValueError("l'auteur et la licence sont obligatoires")
    if not src.is_dir():
        raise ValueError(f"dossier introuvable : {src}")
    photos = sorted((p for p in src.iterdir() if p.suffix.lower() in EXTENSIONS),
                    key=lambda p: natural_key(p.name))
    if not photos:
        raise ValueError(f"aucune photo dans {src}")
    if out.is_dir() and any(out.glob(f"photo_{lot}_*")):
        raise ValueError(f"le lot « {lot} » existe déjà dans {out} : choisir un autre nom")
    if any(p.suffix.lower() in {".heic", ".heif"} for p in photos):
        try:
            from pillow_heif import register_heif_opener
        except ImportError:
            raise ValueError("photos HEIC : installer d'abord pillow-heif "
                             "(pip install pillow-heif)") from None
        register_heif_opener()

    out.mkdir(parents=True, exist_ok=True)
    result = {"importees": 0, "illisibles": 0, "sans_focale": 0, "avec_gps": 0}
    new = not manifest.is_file()
    with open(manifest, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if new:
            writer.writerow(FIELDS)
        for photo in photos:
            name = f"photo_{lot}_{result['importees']:06d}.jpg"
            try:
                has_focal = to_jpeg(photo, out / name, max_side)
                position = read_gps(photo)
            except (OSError, SyntaxError) as error:  # Pillow : fichier abîmé ou inconnu
                (out / name).unlink(missing_ok=True)
                print(f"illisible, ignorée : {photo.name} ({error})")
                result["illisibles"] += 1
                continue
            writer.writerow([name, photo.name, author, license_, url, date.today().isoformat()])
            f.flush()
            if position and geo:
                append_geo(geo, name, position)
                result["avec_gps"] += 1
            result["importees"] += 1
            result["sans_focale"] += not has_focal
    return result


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("src", type=Path, help="dossier contenant les photos d'origine")
    p.add_argument("--lot", required=True, help="nom court du lot, par exemple burj-sol")
    p.add_argument("--auteur", required=True)
    p.add_argument("--licence", required=True)
    p.add_argument("--url", default="")
    p.add_argument("--out", type=Path, default=Path("data/frames"))
    p.add_argument("--manifest", type=Path, default=Path("sources_photos.csv"))
    p.add_argument("--geo", type=Path, default=Path("data/geo/photos.csv"),
                   help="positions GPS, gardées hors des images et hors de Git")
    p.add_argument("--taille-max", type=int, default=1600)
    args = p.parse_args()
    try:
        result = import_photos(args.src, args.out, args.lot, args.auteur, args.licence, args.url,
                               args.manifest, args.taille_max, args.geo)
    except ValueError as error:
        p.error(str(error))
    print(f"{result['importees']} photos dans {args.out}, {result['illisibles']} illisibles, "
          f"{result['sans_focale']} sans focale connue, {result['avec_gps']} avec GPS")
    print(f"Provenance : {args.manifest}")


if __name__ == "__main__":
    main()
