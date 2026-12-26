"""Montre comment les vidéos d'un modèle COLMAP (texte) sont reliées entre elles."""
import argparse
import re
from itertools import combinations
from pathlib import Path

from .clean import read_images


def video_of(name: str) -> str:
    """dubai_10_004196.jpg -> dubai_10"""
    return re.sub(r"_\d+$", "", Path(name).stem)


def links(images) -> tuple[dict, dict, dict]:
    """Images par vidéo, points 3D par vidéo, et points communs à chaque paire de vidéos."""
    counts: dict[str, int] = {}
    points: dict[str, set] = {}
    for pose, observed in images:
        video = video_of(pose[9])
        counts[video] = counts.get(video, 0) + 1
        points.setdefault(video, set()).update(p for p in observed[2::3] if p != "-1")
    shared = {(a, b): len(points[a] & points[b]) for a, b in combinations(sorted(points), 2)}
    return counts, points, shared


def weak_videos(images, threshold=0.10) -> list[str]:
    """Vidéos dont trop peu de points sont vus aussi par une autre vidéo."""
    _, points, _ = links(images)
    if len(points) < 2:
        return []
    weak = []
    for video, own in points.items():
        others = set().union(*(s for v, s in points.items() if v != video))
        if len(own & others) < threshold * len(own):
            weak.append(video)
    return sorted(weak)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("model", type=Path, help="par exemple data/poses_multi/atlantis_uniques")
    args = p.parse_args()
    path = args.model / "sparse" / "0" / "images.txt"
    if not path.is_file():
        p.error(f"fichier introuvable : {path}")
    counts, points, shared = links(read_images(path))
    print("Vidéo : images, points 3D, part vue aussi par une autre vidéo")
    for video in sorted(counts):
        others = set().union(*(s for v, s in points.items() if v != video))
        part = len(points[video] & others) / max(len(points[video]), 1)
        print(f"  {video} : {counts[video]} images, {len(points[video])} points, {part:.1%}")
    print("Points communs entre deux vidéos")
    for (a, b), n in sorted(shared.items(), key=lambda item: -item[1]):
        print(f"  {a} - {b} : {n}")


if __name__ == "__main__":
    main()
