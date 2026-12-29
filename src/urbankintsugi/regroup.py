"""Regroupe sans refaire l'appariement : sépare jour/crépuscule/nuit et écarte les fondus."""
import argparse
import csv
import shutil
from pathlib import Path

import cv2
import networkx as nx
import numpy as np

from .frames import read_image
from .outputs import check_output, reset_output
from .tracking import log_run, summarize

LIGHTS = {
    "jour": "an aerial photo of a city in broad daylight",
    "crepuscule": "an aerial photo of a city at sunset or dusk, with an orange or purple sky",
    "nuit": "an aerial photo of a city at night, dark sky and city lights",
}


def is_fade(image: np.ndarray, min_range=60) -> bool:
    """Fondu de montage ou image voilée : presque aucun contraste."""
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    low, high = np.percentile(gray, [5, 95])
    return bool(high - low < min_range)


def build_groups(pairs, lights, min_inliers=80, min_size=10, resolution=1.0):
    """Un graphe par type de lumière, découpé en communautés denses (un lieu chacune)."""
    result = {}
    for light in LIGHTS:
        graph = nx.Graph()
        graph.add_weighted_edges_from(
            (a, b, n) for a, b, n in pairs
            if n >= min_inliers and lights.get(a) == light and lights.get(b) == light)
        if not graph:
            continue
        found = nx.community.louvain_communities(graph, resolution=resolution, seed=0)
        groups = sorted((sorted(g) for g in found if len(g) >= min_size),
                        key=lambda g: (-len(g), g[0]))
        for number, group in enumerate(groups, 1):
            result[f"{light}_{number:02d}"] = group
    return result


def load_clip():
    """CLIP ViT-B-32 : (modèle, préparation des images, découpage du texte, appareil)."""
    import open_clip
    import torch
    from huggingface_hub import hf_hub_download
    from safetensors.torch import load

    device = "cuda" if torch.cuda.is_available() else "cpu"
    model, _, preprocess = open_clip.create_model_and_transforms("ViT-B-32")
    # Lecture complète en mémoire : la lecture mappée de safetensors plante sur certains Windows.
    weights = Path(hf_hub_download("laion/CLIP-ViT-B-32-laion2B-s34B-b79K",
                                   "open_clip_model.safetensors"))
    state = load(weights.read_bytes())
    model.load_state_dict({k: v for k, v in state.items() if k in model.state_dict()})
    return model.eval().to(device), preprocess, open_clip.get_tokenizer("ViT-B-32"), device


def classify(paths, batch_size=32) -> dict[str, str]:
    import torch
    from PIL import Image

    model, preprocess, tokenizer, device = load_clip()
    print(f"CLIP sur {device}, {len(paths)} images")
    names = list(LIGHTS)
    result = {}
    with torch.inference_mode():
        tokens = tokenizer(list(LIGHTS.values())).to(device)
        text = model.encode_text(tokens)
        text /= text.norm(dim=-1, keepdim=True)
        for start in range(0, len(paths), batch_size):
            batch = paths[start:start + batch_size]
            images = []
            for path in batch:
                with Image.open(path) as image:
                    images.append(preprocess(image.convert("RGB")))
            features = model.encode_image(torch.stack(images).to(device))
            best = (features @ text.T).argmax(dim=-1).tolist()
            result.update({p.name: names[i] for p, i in zip(batch, best)})
    return result


def classify_with_cache(paths, cache: Path, classifier=classify) -> dict[str, str]:
    """CLIP ne traite que les images nouvelles ou remplacées (nom et taille)."""
    known = {}
    if cache.is_file():
        with open(cache, encoding="utf-8") as f:
            known = {(r["image"], int(r["size"])): r["light"] for r in csv.DictReader(f)}
    keys = {p: (p.name, p.stat().st_size) for p in paths}
    todo = [p for p in paths if keys[p] not in known]
    print(f"{len(paths) - len(todo)} images déjà classées, {len(todo)} à classer")
    if todo:
        found = classifier(todo)
        known.update({keys[p]: found[p.name] for p in todo})
        cache.parent.mkdir(parents=True, exist_ok=True)
        with open(cache, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["image", "size", "light"])
            writer.writerows((*key, light) for key, light in known.items())
    return {p.name: known[keys[p]] for p in paths}


def previous_groups(folder: Path) -> bool:
    return (folder / "groupes.html").is_file()


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--frames", type=Path, default=Path("data/frames_import"))
    p.add_argument("--verified", type=Path, default=Path("data/retrieval_import/verified.csv"))
    p.add_argument("--out", type=Path, default=Path("data/groups_light"))
    p.add_argument("--min-inliers", type=int, default=80)
    p.add_argument("--min-size", type=int, default=10)
    p.add_argument("--resolution", type=float, default=1.0, help="plus grand = groupes plus petits")
    p.add_argument("--lights", type=Path, default=Path("data/cache/lights.csv"))
    args = p.parse_args()
    inputs = [args.frames, args.verified, args.lights]
    try:  # avant CLIP, qui est long
        check_output(args.out, inputs, "regroup", previous_groups)
    except ValueError as error:
        p.error(str(error))
    with open(args.verified, encoding="utf-8") as f:
        pairs = [(r["image_a"], r["image_b"], int(r["inliers"])) for r in csv.DictReader(f)]
    paths, fades = [], 0
    for path in sorted(args.frames.glob("*.jpg")):
        if is_fade(read_image(path)):
            fades += 1
        else:
            paths.append(path)
    print(f"{fades} fondus ou images voilées écartés")
    lights = classify_with_cache(paths, args.lights)
    groups = build_groups(pairs, lights, args.min_inliers, args.min_size, args.resolution)
    reset_output(args.out, inputs, "regroup", previous_groups)
    page = ['<meta charset="utf-8"><body>']
    for name, group in groups.items():
        (args.out / name).mkdir()
        page.append(f"<h2>{name} : {len(group)} images</h2>")
        for image in group:
            shutil.copy2(args.frames / image, args.out / name / image)
            page.append(f'<img src="{name}/{image}" width="240" title="{image}">')
        print(f"{name} : {len(group)}")
    (args.out / "groupes.html").write_text("".join(page), encoding="utf-8")
    params = {"min_inliers": args.min_inliers, "min_size": args.min_size,
              "resolution": args.resolution, "frames": str(args.frames)}
    metrics = {**summarize(groups), "images": len(paths) + fades, "fondus": fades}
    log_run(params, metrics, args.out / "groupes.html")
    print(f"Voir {args.out / 'groupes.html'}")


if __name__ == "__main__":
    main()
