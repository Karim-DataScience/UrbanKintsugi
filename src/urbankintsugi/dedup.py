"""Écarte les images quasi identiques d'un dossier avant le calcul des poses."""
import argparse
import csv
import shutil
from pathlib import Path

import cv2
import numpy as np

from .frames import read_image
from .poses import natural_key

SIZE = (64, 36)
EXTENSIONS = {".jpg", ".jpeg", ".png"}


def thumbnail(image: np.ndarray) -> np.ndarray:
    """Miniature grise centrée sur sa moyenne : un écart de luminosité global est ignoré."""
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if image.ndim == 3 else image
    small = cv2.resize(gray, SIZE, interpolation=cv2.INTER_AREA).astype(np.float32)
    return (small - small.mean()).ravel()


def find_duplicates(files: list[Path], threshold=4.0) -> tuple[list[Path], list[tuple]]:
    """Retourne (images gardées, [(image écartée, image gardée proche, écart)])."""
    kept: list[Path] = []
    removed = []
    thumbs = np.empty((len(files), SIZE[0] * SIZE[1]), np.float32)
    for path in files:
        image = read_image(path)
        if image is None:
            print(f"image illisible, ignorée : {path.name}")
            continue
        small = thumbnail(image)
        if kept:
            gaps = np.abs(thumbs[:len(kept)] - small).mean(axis=1)
            nearest = int(gaps.argmin())
            if gaps[nearest] < threshold:
                removed.append((path, kept[nearest], float(gaps[nearest])))
                continue
        thumbs[len(kept)] = small
        kept.append(path)
    return kept, removed


def dedup(folder: Path, out: Path, threshold=4.0) -> tuple[int, int]:
    """Copie les images uniques dans `out` ; `folder` n'est jamais modifié."""
    source, target = folder.resolve(), out.resolve()
    if target == source or source in target.parents or target in source.parents:
        raise ValueError("le dossier de sortie doit être séparé du dossier d'origine")
    report = out / "doublons.csv"
    if out.exists() and any(out.iterdir()) and not report.exists():
        raise ValueError(f"{out} contient déjà des fichiers qui ne viennent pas de cet outil")
    files = sorted((p for p in folder.iterdir() if p.suffix.lower() in EXTENSIONS),
                   key=lambda p: natural_key(p.name))
    if not files:
        raise ValueError(f"aucune image dans {folder}")
    kept, removed = find_duplicates(files, threshold)
    out.mkdir(parents=True, exist_ok=True)
    for old in out.iterdir():
        if old.suffix.lower() in EXTENSIONS:
            old.unlink()
    for path in kept:
        shutil.copy2(path, out / path.name)
    with open(report, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["image_ecartee", "proche_de", "ecart"])
        writer.writerows((a.name, b.name, f"{gap:.2f}") for a, b, gap in removed)
    return len(kept), len(removed)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("images", type=Path, help="par exemple data/sites/atlantis")
    p.add_argument("--out", type=Path, help="par défaut : <dossier>_uniques")
    p.add_argument("--seuil", type=float, default=4.0,
                   help="écart moyen sous lequel deux images sont des doublons (0 à 255)")
    args = p.parse_args()
    out = args.out or args.images.with_name(args.images.name + "_uniques")
    try:
        kept, removed = dedup(args.images, out, args.seuil)
    except ValueError as error:
        p.error(str(error))
    print(f"{kept} images gardées, {removed} doublons écartés (seuil {args.seuil})")
    print(f"Images : {out}")
    print(f"Détail : {out / 'doublons.csv'}")


if __name__ == "__main__":
    main()
