"""Retire d'un modèle COLMAP (texte) les caméras et les points placés très loin de la scène."""
import argparse
import shutil
from pathlib import Path

import numpy as np

from .outputs import reset_output


def read_images(path: Path) -> list[tuple[list[str], list[str]]]:
    """Deux lignes par image : la pose et le nom, puis les points observés."""
    lines = [line for line in path.read_text(encoding="utf-8").splitlines()
             if not line.startswith("#")]
    return [(lines[i].split(maxsplit=9), lines[i + 1].split()) for i in range(0, len(lines), 2)]


def centre(pose: list[str]) -> np.ndarray:
    w, x, y, z = np.array(pose[1:5], float) / np.linalg.norm(np.array(pose[1:5], float))
    rotation = np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
    ])
    return -rotation.T @ np.array(pose[5:8], float)


def find_outliers(images, factor=20.0) -> tuple[set[str], np.ndarray, float]:
    """Caméras à plus de `factor` fois la distance médiane du centre de la scène."""
    centres = np.array([centre(pose) for pose, _ in images])
    middle = np.median(centres, axis=0)
    distances = np.linalg.norm(centres - middle, axis=1)
    typical = float(np.median(distances))
    far = {pose[0] for (pose, _), d in zip(images, distances) if d > factor * typical}
    return far, middle, typical


def clean(model: Path, out: Path, factor=20.0) -> dict[str, int]:
    """`model` contient sparse/0 et images ; écrit la même structure nettoyée dans `out`."""
    sparse = model / "sparse" / "0"
    images = read_images(sparse / "images.txt")
    far, middle, typical = find_outliers(images, factor)
    points, kept_points = [], set()
    total = 0
    for line in (sparse / "points3D.txt").read_text(encoding="utf-8").splitlines():
        if line.startswith("#"):
            continue
        total += 1
        parts = line.split()
        track = [pair for pair in zip(parts[8::2], parts[9::2]) if pair[0] not in far]
        near = np.linalg.norm(np.array(parts[1:4], float) - middle) <= 5 * factor * typical
        if len(track) >= 2 and near:
            kept_points.add(parts[0])
            points.append(" ".join(parts[:8] + [value for pair in track for value in pair]))

    reset_output(out, [model], "clean",
                 legacy=lambda folder: {p.name for p in folder.iterdir()} == {"images", "sparse"})
    (out / "sparse" / "0").mkdir(parents=True)
    (out / "images").mkdir()
    cameras, lines = set(), []
    for pose, observed in images:
        if pose[0] in far:
            continue
        cameras.add(pose[8])
        observed = list(observed)
        for i in range(2, len(observed), 3):
            if observed[i] not in kept_points:
                observed[i] = "-1"
        lines += [" ".join(pose), " ".join(observed)]
        shutil.copy2(model / "images" / pose[9], out / "images" / pose[9])
    camera_lines = [line for line in (sparse / "cameras.txt").read_text(encoding="utf-8").splitlines()
                    if not line.startswith("#") and line.split()[0] in cameras]
    for name, content in (("cameras", camera_lines), ("images", lines), ("points3D", points)):
        text = "".join(f"{line}\n" for line in content)
        (out / "sparse" / "0" / f"{name}.txt").write_text(text, encoding="utf-8")
    return {"images": len(images) - len(far), "cameras_retirees": len(far),
            "points": len(points), "points_retires": total - len(points)}


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("model", type=Path, help="par exemple data/poses_multi/atlantis")
    p.add_argument("--out", type=Path, help="par défaut : <model>_propre")
    p.add_argument("--factor", type=float, default=20.0)
    args = p.parse_args()
    out = args.out or args.model.with_name(args.model.name + "_propre")
    try:
        result = clean(args.model, out, args.factor)
    except ValueError as error:
        p.error(str(error))
    print(f"{result['images']} images gardées, {result['cameras_retirees']} caméras retirées, "
          f"{result['points']} points gardés, {result['points_retires']} retirés")
    print(f"Modèle nettoyé : {out}")


if __name__ == "__main__":
    main()
