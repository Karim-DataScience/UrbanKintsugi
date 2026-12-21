"""Extraction d'images : échantillonnage, rejet des images floues, redimensionnement."""
from pathlib import Path

import cv2
import numpy as np


def sharpness(image: np.ndarray) -> float:
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    return float(cv2.Laplacian(gray, cv2.CV_64F).var())


def resize_max(image: np.ndarray, max_side: int) -> np.ndarray:
    h, w = image.shape[:2]
    scale = max_side / max(h, w)
    if scale >= 1:
        return image
    return cv2.resize(image, (round(w * scale), round(h * scale)), interpolation=cv2.INTER_AREA)


def extract(video: Path, out_dir: Path, every_s=1.0, min_sharpness=60.0, max_side=1600) -> int:
    """Garde l'image la plus nette de chaque fenêtre de `every_s` secondes."""
    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        raise OSError(f"vidéo illisible : {video}")
    window = max(1, round((cap.get(cv2.CAP_PROP_FPS) or 30) * every_s))
    out_dir.mkdir(parents=True, exist_ok=True)
    index, saved, best, best_score = 0, 0, None, -1.0
    while True:
        ok, frame = cap.read()
        if ok:
            small = resize_max(frame, max_side)
            score = sharpness(small)
            if score > best_score:
                best, best_score = small, score
            index += 1
        if best is not None and (not ok or index % window == 0):
            if best_score >= min_sharpness:
                cv2.imwrite(str(out_dir / f"{video.stem}_{saved:06d}.jpg"), best)
                saved += 1
            best, best_score = None, -1.0
        if not ok:
            break
    cap.release()
    return saved
