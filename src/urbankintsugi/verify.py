"""Étape D : vérification géométrique (ALIKED + LightGlue) puis groupes d'images."""
import argparse
import csv
import shutil
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np

from .cache import verify_with_cache
from .grouping import group_images
from .outputs import check_output, reset_output


def unique_pairs(rows) -> list[tuple[str, str]]:
    """(a, b) et (b, a) ne sont vérifiées qu'une fois."""
    return sorted({tuple(sorted((r["image_a"], r["image_b"]))) for r in rows})


def count_inliers(pts0, pts1, min_shift=2.0) -> int:
    """Correspondances cohérentes avec une même géométrie 3D.

    Les points restés à la même place (logo, texte incrusté) sont ignorés.
    """
    moved = np.linalg.norm(pts0 - pts1, axis=1) > min_shift
    pts0, pts1 = pts0[moved], pts1[moved]
    if len(pts0) < 8:
        return 0
    try:
        _, mask = cv2.findFundamentalMat(pts0, pts1, cv2.USAC_MAGSAC, 1.5, 0.999, 10000)
    except cv2.error:  # paire dégénérée : OpenCV ne trouve aucun modèle
        return 0
    return 0 if mask is None else int(mask.sum())


def match_pairs(frames: Path, pairs):
    import torch
    from lightglue import ALIKED, LightGlue
    from lightglue.utils import load_image, rbd

    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"ALIKED + LightGlue sur {device}, {len(pairs)} paires")
    extractor = ALIKED(max_num_keypoints=2048).eval().to(device)
    matcher = LightGlue(features="aliked").eval().to(device)

    @lru_cache(maxsize=1000)  # borne la mémoire GPU sur les grands lots
    def features(name):
        return extractor.extract(load_image(frames / name).to(device))

    with torch.inference_mode():
        for done, (a, b) in enumerate(pairs, 1):
            fa, fb = features(a), features(b)
            out = matcher({"image0": fa, "image1": fb})
            f0, f1, m = rbd(fa), rbd(fb), rbd(out)["matches"]
            pts0 = f0["keypoints"][m[:, 0]].cpu().numpy()
            pts1 = f1["keypoints"][m[:, 1]].cpu().numpy()
            yield a, b, count_inliers(pts0, pts1)
            if done % 100 == 0:
                print(f"  {done}/{len(pairs)}")


def export_groups(groups, frames: Path, out: Path) -> None:
    """Un dossier par groupe et une page HTML pour les contrôler."""
    reset_output(out, [frames], "verify", legacy=lambda folder: (folder / "groupes.html").is_file())
    page = ['<meta charset="utf-8"><body>']
    for number, group in enumerate(groups, 1):
        folder = out / f"groupe_{number:02d}"
        folder.mkdir()
        page.append(f"<h2>{folder.name} : {len(group)} images</h2>")
        for name in group:
            shutil.copy2(frames / name, folder / name)
            page.append(f'<img src="{folder.name}/{name}" width="240" title="{name}">')
    (out / "groupes.html").write_text("".join(page), encoding="utf-8")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--frames", type=Path, default=Path("data/frames"))
    p.add_argument("--pairs", type=Path, default=Path("data/retrieval/pairs.csv"))
    p.add_argument("--out", type=Path, default=Path("data/groups"))
    p.add_argument("--cache", type=Path, default=Path("data/cache/verified.csv"))
    p.add_argument("--min-inliers", type=int, default=50)
    args = p.parse_args()
    try:  # avant le calcul, qui peut durer des heures
        check_output(args.out, [args.frames, args.pairs, args.cache], "verify",
                     legacy=lambda folder: (folder / "groupes.html").is_file())
    except ValueError as error:
        p.error(str(error))
    with open(args.pairs, encoding="utf-8") as f:
        pairs = unique_pairs(csv.DictReader(f))
    verified = args.pairs.with_name("verified.csv")
    results = verify_with_cache(args.frames, pairs, args.cache, verified, match_pairs)
    with open(verified, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["image_a", "image_b", "inliers"])
        writer.writerows(results)
    groups = group_images(results, min_inliers=args.min_inliers)
    export_groups(groups, args.frames, args.out)
    print(f"{len(groups)} groupes : {[len(g) for g in groups]}")
    print(f"Voir {args.out / 'groupes.html'}")


if __name__ == "__main__":
    main()
