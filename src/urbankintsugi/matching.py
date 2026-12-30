"""Correspondances ALIKED + LightGlue écrites dans la base de COLMAP, à la place de SIFT.

Elles tiennent mieux les grands écarts de point de vue et utilisent la carte graphique par
PyTorch, comme la vérification des paires.
"""
from pathlib import Path

import numpy as np


def aliked_lightglue(images: Path, names: list[str], max_size: int):
    """Retourne (points de chaque image, fonction qui apparie deux images)."""
    import torch
    from lightglue import ALIKED, LightGlue
    from lightglue.utils import load_image, rbd

    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"ALIKED + LightGlue sur {device}, {len(names)} images")
    extractor = ALIKED(max_num_keypoints=4096).eval().to(device)
    matcher = LightGlue(features="aliked").eval().to(device)
    features = {}
    with torch.inference_mode():
        for name in names:
            found = extractor.extract(load_image(images / name).to(device), resize=max_size)
            features[name] = {key: value.cpu() for key, value in found.items()}
    keypoints = {name: rbd(f)["keypoints"].numpy() for name, f in features.items()}

    def match(a: str, b: str) -> np.ndarray:
        fa, fb = ({k: v.to(device) for k, v in features[n].items()} for n in (a, b))
        with torch.inference_mode():
            return rbd(matcher({"image0": fa, "image1": fb}))["matches"].cpu().numpy()

    return keypoints, match


def fill_database(database: Path, images: Path, pairs, max_size=1600, min_matches=15,
                  min_shift=2.0) -> None:
    """Crée la base COLMAP (images, points, correspondances) et vérifie la géométrie."""
    import pycolmap

    pycolmap.Database.open(database).close()  # import_images exige une base existante
    pycolmap.import_images(database, images)
    names = sorted({name for pair in pairs for name in pair})
    keypoints, match = aliked_lightglue(images, names, max_size)
    written = []
    with pycolmap.Database.open(database) as db:
        ids = {image.name: image.image_id for image in db.read_all_images()}
        for name in names:
            # COLMAP place le centre du premier pixel en (0.5, 0.5)
            db.write_keypoints(ids[name], (keypoints[name] + 0.5).astype(np.float32))
        for done, (a, b) in enumerate(pairs, 1):
            matches = match(a, b)
            # un point resté au même endroit est un logo ou un texte incrusté
            shift = keypoints[a][matches[:, 0]] - keypoints[b][matches[:, 1]]
            matches = matches[np.linalg.norm(shift, axis=1) > min_shift]
            if len(matches) >= min_matches:
                db.write_matches(ids[a], ids[b], matches.astype(np.uint32))
                written.append((a, b))
            if done % 500 == 0:
                print(f"  {done}/{len(pairs)} paires")
    listed = database.with_name("pairs.txt")
    listed.write_text("".join(f"{a} {b}\n" for a, b in written), encoding="utf-8")
    print(f"{len(written)} paires avec correspondances sur {len(pairs)}")
    pycolmap.verify_matches(database, listed)
