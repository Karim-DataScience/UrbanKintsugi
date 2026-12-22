"""Extraction d'images avec ffmpeg, rejet des images floues, cache par vidéo."""
import json
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np


def sharpness(image: np.ndarray) -> float:
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    return float(cv2.Laplacian(gray, cv2.CV_64F).var())


def read_image(path: Path):
    """cv2.imread échoue sous Windows sur les chemins accentués : on lit les octets."""
    data = np.fromfile(path, dtype=np.uint8)
    return cv2.imdecode(data, cv2.IMREAD_COLOR) if data.size else None


def frames_of(out_dir: Path, stem: str) -> list[Path]:
    pattern = re.compile(re.escape(stem) + r"_\d{6,}\.jpg")
    return sorted(p for p in out_dir.iterdir() if pattern.fullmatch(p.name))


def _keep_if_sharp(path: Path, threshold: float) -> bool:
    image = read_image(path)
    if image is not None and sharpness(image) >= threshold:
        return True
    path.unlink()
    return False


def extract(video: Path, out_dir: Path, every_s=1.0, min_sharpness=60.0, max_side=1600,
            force=False) -> int:
    """Une image toutes les `every_s` secondes. Ne refait rien si la vidéo est déjà traitée."""
    if not video.is_file():
        raise OSError(f"vidéo introuvable : {video}")
    stat = video.stat()
    key = {"size": stat.st_size, "mtime": stat.st_mtime_ns, "every": every_s,
           "min_sharpness": min_sharpness, "max_side": max_side}
    marker = out_dir / ".cache" / f"{video.stem}.json"
    if not force and marker.is_file():
        saved = json.loads(marker.read_text(encoding="utf-8"))
        if saved["key"] == key and len(frames_of(out_dir, video.stem)) == saved["count"]:
            print(f"{video.name} : déjà extraite")
            return saved["count"]
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.unlink(missing_ok=True)
    for old in frames_of(out_dir, video.stem):
        old.unlink()
    scale = (f"scale='min({max_side},iw)':'min({max_side},ih)'"
             ":force_original_aspect_ratio=decrease")
    target = str(out_dir / video.stem).replace("%", "%%") + "_%06d.jpg"
    subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-stats", "-hwaccel", "auto",
         "-i", str(video), "-vf", f"fps=1/{every_s},{scale}", "-q:v", "2",
         "-start_number", "0", "-y", target],
        check=True,
    )
    with ThreadPoolExecutor() as pool:
        count = sum(pool.map(lambda p: _keep_if_sharp(p, min_sharpness),
                             frames_of(out_dir, video.stem)))
    marker.write_text(json.dumps({"key": key, "count": count}), encoding="utf-8")
    return count
