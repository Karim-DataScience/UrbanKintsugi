"""Propose un nom de bâtiment pour chaque groupe d'images, avec CLIP.

C'est une proposition à vérifier : CLIP peut confondre des tours qui se ressemblent.
"""
import argparse
import csv
import html
import os
from pathlib import Path

import numpy as np

from .buildings import load_buildings
from .outputs import check_output, reset_output
from .poses import natural_key
from .regroup import load_clip

# Descriptions sans bâtiment précis : elles évitent de nommer de force n'importe quelle image.
OTHERS = [
    "an aerial photo of an ordinary city district with many buildings",
    "an aerial photo of a road and highway interchange",
    "an aerial photo of a beach and the sea",
    "an aerial photo of the desert",
    "a title screen with text",
]


def sample(folder: Path, count: int) -> list[Path]:
    """Au plus `count` images réparties sur tout le groupe."""
    images = sorted((p for p in folder.iterdir() if p.suffix.lower() in {".jpg", ".jpeg", ".png"}),
                    key=lambda p: natural_key(p.name))
    if len(images) <= count:
        return images
    return [images[i] for i in np.linspace(0, len(images) - 1, count).round().astype(int)]


def vote(probabilities: np.ndarray, names: list[str], min_share=0.6) -> tuple[str, str, float]:
    """(nom retenu, meilleur candidat, part des images qui le choisissent).

    `probabilities` : une ligne par image ; les colonnes au-delà de `names` sont les « autres ».
    """
    best = probabilities.argmax(axis=1)
    shares = np.array([(best == i).mean() for i in range(len(names))])
    winner = int(shares.argmax())
    share = float(shares[winner])
    if share == 0:
        return "inconnu", "", 0.0
    return (names[winner] if share >= min_share else "inconnu"), names[winner], share


def clip_scorer(prompts: list[str]):
    """Retourne une fonction : images -> probabilité de chaque description."""
    import torch
    from PIL import Image

    model, preprocess, tokenizer, device = load_clip()
    print(f"CLIP sur {device}")
    with torch.inference_mode():
        text = model.encode_text(tokenizer(prompts).to(device))
        text /= text.norm(dim=-1, keepdim=True)

    def score(paths: list[Path]) -> np.ndarray:
        images = []
        for path in paths:
            with Image.open(path) as image:
                images.append(preprocess(image.convert("RGB")))
        with torch.inference_mode():
            features = model.encode_image(torch.stack(images).to(device))
            features /= features.norm(dim=-1, keepdim=True)
            return (100 * features @ text.T).softmax(dim=-1).cpu().numpy()

    return score


def name_groups(groups: Path, out: Path, buildings: list[dict], scorer, count=20,
                min_share=0.6) -> list[dict]:
    """Écrit out/noms.csv et out/noms.html ; les dossiers des groupes ne sont pas modifiés."""
    folders = sorted((p for p in groups.iterdir() if p.is_dir()), key=lambda p: natural_key(p.name))
    if not folders:
        raise ValueError(f"aucun groupe dans {groups}")
    names = [b["name"] for b in buildings]
    rows, samples = [], {}
    for folder in folders:
        paths = sample(folder, count)
        if not paths:
            continue
        name, candidate, share = vote(scorer(paths), names, min_share)
        rows.append({"groupe": folder.name, "nom": name, "candidat": candidate,
                     "part": round(share, 2), "images_testees": len(paths)})
        samples[folder.name] = paths[:: max(len(paths) // 4, 1)][:4]

    reset_output(out, [groups], "nommer")
    with open(out / "noms.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, ["groupe", "nom", "candidat", "part", "images_testees"])
        writer.writeheader()
        writer.writerows(rows)
    page = ['<meta charset="utf-8"><body>']
    for row in sorted(rows, key=lambda r: (r["nom"] == "inconnu", r["nom"], -r["part"])):
        page.append(f"<h2>{html.escape(row['nom'])} — {row['groupe']}</h2>"
                    f"<p>candidat : {html.escape(row['candidat'])} ({row['part']:.0%})</p>")
        for path in samples[row["groupe"]]:
            link = Path(os.path.relpath(path.resolve(), out.resolve())).as_posix()
            page.append(f'<img src="{link}" width="240">')
    (out / "noms.html").write_text("".join(page), encoding="utf-8")
    return rows


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--groups", type=Path, default=Path("data/groups_photos"))
    p.add_argument("--out", type=Path, default=Path("data/noms"))
    p.add_argument("--batiments", type=Path, default=Path("buildings.yaml"))
    p.add_argument("--images", type=int, default=20, help="images testées par groupe")
    p.add_argument("--part", type=float, default=0.6,
                   help="part des images qui doivent désigner le même bâtiment")
    args = p.parse_args()
    try:
        buildings = load_buildings(args.batiments)
        if not args.groups.is_dir():
            raise ValueError(f"dossier introuvable : {args.groups}")
        check_output(args.out, [args.groups], "nommer")
        prompts = [f"an aerial photo of {b['name']} in Dubai" for b in buildings] + OTHERS
        rows = name_groups(args.groups, args.out, buildings, clip_scorer(prompts), args.images,
                           args.part)
    except ValueError as error:
        p.error(str(error))
    named = [r for r in rows if r["nom"] != "inconnu"]
    print(f"{len(named)} groupes nommés sur {len(rows)}")
    for name in sorted({r["nom"] for r in named}):
        print(f"  {name} : {', '.join(r['groupe'] for r in named if r['nom'] == name)}")
    print(f"Voir {args.out / 'noms.html'}")


if __name__ == "__main__":
    main()
