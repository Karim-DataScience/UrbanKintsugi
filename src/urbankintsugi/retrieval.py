"""Étape C : images similaires avec MegaLoc. Sorties : pairs.csv et une planche HTML."""
import argparse
import csv
import html
import os
from pathlib import Path

import numpy as np


def video_and_index(name: str) -> tuple[str, int]:
    """'dubai_01_000042.jpg' -> ('dubai_01', 42)."""
    video, _, index = Path(name).stem.rpartition("_")
    return video, int(index)


def top_matches(names, descriptors, k=5, min_gap=10) -> dict[str, list[tuple[str, float]]]:
    """Les k plus proches voisins, sans les images voisines dans le temps d'une même vidéo."""
    similarities = descriptors @ descriptors.T
    meta = [video_and_index(n) for n in names]
    result = {}
    for i, name in enumerate(names):
        found = []
        for j in np.argsort(-similarities[i]):
            same_moment = meta[i][0] == meta[j][0] and abs(meta[i][1] - meta[j][1]) < min_gap
            if not same_moment:
                found.append((names[j], float(similarities[i, j])))
            if len(found) == k:
                break
        result[name] = found
    return result


def describe(paths, batch_size=16) -> np.ndarray:
    import torch
    import torchvision.transforms as tfm
    from PIL import Image

    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"MegaLoc sur {device}, {len(paths)} images")
    model = torch.hub.load("gmberton/MegaLoc", "get_trained_model").eval().to(device)
    transform = tfm.Compose([
        tfm.ToTensor(),
        tfm.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
        tfm.Resize(size=[322, 322], antialias=True),
    ])
    batches = []
    with torch.inference_mode():
        for start in range(0, len(paths), batch_size):
            images = [transform(Image.open(p).convert("RGB"))
                      for p in paths[start:start + batch_size]]
            batches.append(model(torch.stack(images).to(device)).cpu().numpy())
    return np.concatenate(batches)


def write_report(matches, frames: Path, out: Path, every=10) -> None:
    def cell(name, label):
        src = html.escape(Path(os.path.relpath(frames / name, out)).as_posix())
        return f'<figure><img src="{src}" width="280"><figcaption>{label}</figcaption></figure>'

    rows = []
    for query in list(matches)[::every]:
        cells = [cell(query, f"<b>requête</b> {html.escape(query)}")]
        cells += [cell(n, f"{s:.2f}") for n, s in matches[query]]
        rows.append(f'<div style="display:flex;gap:6px">{"".join(cells)}</div><hr>')
    (out / "planche.html").write_text(
        '<meta charset="utf-8"><body>' + "".join(rows), encoding="utf-8")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--frames", type=Path, default=Path("data/frames"))
    p.add_argument("--out", type=Path, default=Path("data/retrieval"))
    p.add_argument("-k", type=int, default=5)
    args = p.parse_args()
    paths = sorted(args.frames.glob("*.jpg"))
    if not paths:
        raise SystemExit(f"aucune image dans {args.frames}")
    args.out.mkdir(parents=True, exist_ok=True)
    matches = top_matches([x.name for x in paths], describe(paths), k=args.k)
    with open(args.out / "pairs.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["image_a", "image_b", "similarite"])
        writer.writerows((a, b, f"{s:.4f}") for a, found in matches.items() for b, s in found)
    write_report(matches, args.frames, args.out)
    print(f"Terminé : {args.out / 'planche.html'}")


if __name__ == "__main__":
    main()
