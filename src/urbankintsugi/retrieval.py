"""Étape C : images similaires avec MegaLoc. Sorties : pairs.csv et une planche HTML."""
import argparse
import csv
import html
import os
import re
from pathlib import Path

import numpy as np


def video_and_index(name: str) -> tuple[str, int | None]:
    """'dubai_01_000042.jpg' -> ('dubai_01', 42).

    Une photo ('photo_...') n'a pas d'ordre dans le temps : son index est None, comme celui d'une
    image sans numéro.
    """
    stem = Path(name).stem
    match = re.fullmatch(r"(.+)_(\d+)", stem)
    series = match[1] if match else stem
    if series == "photo" or series.startswith(("photo_", "photo-")):
        return series, None
    if not match:
        return "sans_numero", None
    return series, int(match[2])


def top_matches(names, descriptors, k=5, min_gap=10,
                per_source=1, step=1) -> dict[str, list[tuple[str, float]]]:
    """Les k plus proches voisins, plus les `per_source` meilleurs de chaque autre source.

    Une source est une vidéo ou un lot de photos. Sans cela, les quasi-doublons d'une vidéo peuvent
    occuper les k places et empêcher toute comparaison avec les autres. Les images proches dans le
    temps d'une même vidéo sont ignorées. Dans une vidéo, seule une image sur `step` cherche dans
    les autres sources : ses voisines dans le temps se ressemblent et multiplieraient les paires.
    """
    similarities = descriptors @ descriptors.T
    meta = [video_and_index(n) for n in names]
    series = np.array([s for s, _ in meta])
    index = np.array([np.nan if i is None else i for _, i in meta], dtype=float)
    members = {s: np.flatnonzero(series == s) for s in np.unique(series)}

    def best(candidates, scores, count):
        return candidates[np.argsort(-scores[candidates], kind="stable")[:count]]

    result = {}
    for i, name in enumerate(names):
        scores = similarities[i]
        # une comparaison avec nan est fausse : photos et images sans numéro ne sont pas écartées
        allowed = ~((series == series[i]) & (np.abs(index - index[i]) < min_gap))
        allowed[i] = False
        chosen = set(best(np.flatnonzero(allowed), scores, k).tolist())
        searches_elsewhere = np.isnan(index[i]) or index[i] % step == 0  # photos : toujours
        for source, candidates in members.items():
            if searches_elsewhere and source != series[i]:
                chosen.update(best(candidates, scores, per_source).tolist())
        result[name] = [(names[j], float(scores[j]))
                        for j in sorted(chosen, key=lambda j: (-scores[j], j))]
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
        rows.append(f'<div style="display:flex;flex-wrap:wrap;gap:6px">{"".join(cells)}</div><hr>')
    (out / "planche.html").write_text(
        '<meta charset="utf-8"><body>' + "".join(rows), encoding="utf-8")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--frames", type=Path, default=Path("data/frames"))
    p.add_argument("--out", type=Path, default=Path("data/retrieval"))
    p.add_argument("-k", type=int, default=5, help="voisins toutes sources confondues")
    p.add_argument("--par-source", type=int, default=1,
                   help="voisins ajoutés dans chaque autre vidéo ou lot de photos (0 : aucun)")
    p.add_argument("--pas", type=int, default=5,
                   help="une image de vidéo sur N cherche dans les autres sources")
    args = p.parse_args()
    if args.pas < 1:
        p.error("--pas doit valoir au moins 1")
    paths = sorted(args.frames.glob("*.jpg"))
    if not paths:
        raise SystemExit(f"aucune image dans {args.frames}")
    args.out.mkdir(parents=True, exist_ok=True)
    matches = top_matches([x.name for x in paths], describe(paths), k=args.k,
                          per_source=args.par_source, step=args.pas)
    with open(args.out / "pairs.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["image_a", "image_b", "similarite"])
        writer.writerows((a, b, f"{s:.4f}") for a, found in matches.items() for b, s in found)
    write_report(matches, args.frames, args.out)
    unique = {tuple(sorted((a, b))) for a, found in matches.items() for b, _ in found}
    print(f"{len(unique)} paires à vérifier (celles déjà en cache ne sont pas recalculées)")
    print(f"Terminé : {args.out / 'planche.html'}")


if __name__ == "__main__":
    main()
