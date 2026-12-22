"""Importe des images déjà extraites : la plus nette sur `step`, redimensionnée."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2

from .frames import read_image, sharpness


def _import_window(window, target: Path, max_side: int, min_sharpness: float) -> bool:
    if target.exists():
        return True
    best, best_score = None, min_sharpness
    for path in window:
        image = read_image(path)
        if image is None:
            continue
        h, w = image.shape[:2]
        scale = max_side / max(h, w)
        if scale < 1:
            image = cv2.resize(image, (round(w * scale), round(h * scale)),
                               interpolation=cv2.INTER_AREA)
        score = sharpness(image)
        if score >= best_score:
            best, best_score = image, score
    if best is None:
        return False
    cv2.imencode(".jpg", best, [cv2.IMWRITE_JPEG_QUALITY, 95])[1].tofile(target)
    return True


def list_images(src: Path) -> list[Path]:
    """Images d'un dossier dans l'ordre numérique (0009 avant 10000)."""
    return sorted((p for p in src.iterdir() if p.suffix.lower() in {".jpg", ".jpeg", ".png"}),
                  key=lambda p: (len(p.stem), p.stem))


def import_frames(src: Path, out: Path, prefix: str, step=4, max_side=1600,
                  min_sharpness=60.0) -> int:
    images = list_images(src)
    out.mkdir(parents=True, exist_ok=True)
    jobs = [(images[i:i + step], out / f"{prefix}_{n:06d}.jpg")
            for n, i in enumerate(range(0, len(images), step))]
    with ThreadPoolExecutor() as pool:
        return sum(pool.map(lambda j: _import_window(*j, max_side, min_sharpness), jobs))


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--src", type=Path, required=True)
    p.add_argument("--out", type=Path, default=Path("data/frames_import"))
    p.add_argument("--prefix", default="lot01")
    p.add_argument("--step", type=int, default=4)
    args = p.parse_args()
    count = import_frames(args.src, args.out, args.prefix, step=args.step)
    print(f"{count} images dans {args.out}")


if __name__ == "__main__":
    main()
