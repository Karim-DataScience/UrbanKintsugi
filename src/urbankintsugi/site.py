"""D'une liste de groupes à un modèle 3D d'un bâtiment, en une seule commande."""
import argparse
import shutil
from pathlib import Path

from .clean import clean
from .dedup import EXTENSIONS, dedup
from .diagnostic import video_of
from .poses import add_options, run

MARKER = "sources.txt"


def gather(sources: list[Path], out: Path) -> int:
    """Réunit les images des dossiers ; une même image présente deux fois n'est copiée qu'une."""
    missing = [str(s) for s in sources if not s.is_dir()]
    if missing:
        raise ValueError(f"dossiers introuvables : {', '.join(missing)}")
    if out.exists() and any(out.iterdir()) and not (out / MARKER).exists():
        raise ValueError(f"{out} existe déjà et n'a pas été créé par cet outil : "
                         "choisir un autre nom")
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    for source in sources:
        for image in source.iterdir():
            if image.suffix.lower() in EXTENSIONS:
                shutil.copy2(image, out / image.name)
    (out / MARKER).write_text("".join(f"{s}\n" for s in sources), encoding="utf-8")
    return sum(p.suffix.lower() in EXTENSIONS for p in out.iterdir())


def without_videos(folder: Path, out: Path, videos: list[str]) -> int:
    """Copie `folder` sans les images des vidéos données."""
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    kept = [p for p in folder.iterdir()
            if p.suffix.lower() in EXTENSIONS and video_of(p.name) not in videos]
    for image in kept:
        shutil.copy2(image, out / image.name)
    return len(kept)


def build(args: argparse.Namespace) -> Path:
    """Retourne le dossier du modèle à entraîner."""
    sources = [s if s.is_dir() else args.groups / s for s in map(Path, args.sources)]
    site = args.sites / args.name
    print(f"{gather(sources, site)} images réunies dans {site}")
    unique = args.sites / f"{args.name}_uniques"
    kept, removed = dedup(site, unique, args.seuil)
    print(f"{kept} images gardées, {removed} doublons écartés")

    model = args.out / args.name
    metrics = run(unique, model, args)
    weak = metrics.get("videos_mal_reliees", [])
    if weak and args.retirer_mal_reliees:
        core = args.sites / f"{args.name}_coeur"
        count = without_videos(unique, core, weak)
        if count >= 3:
            print(f"Nouveau calcul sans {', '.join(weak)} ({count} images)")
            model = args.out / f"{args.name}_coeur"
            metrics = run(core, model, args)
        else:
            print("Aucune vidéo assez reliée : pas de second calcul")
    if not metrics["images_alignees"]:
        raise ValueError("aucune image alignée")
    if metrics.get("cameras_aberrantes"):
        cleaned = model.with_name(model.name + "_propre")
        result = clean(model, cleaned)
        print(f"{result['cameras_retirees']} caméras éloignées retirées")
        model = cleaned
    return model


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("name", help="nom du bâtiment, par exemple atlantis_auto")
    p.add_argument("sources", nargs="+", help="noms de groupes (jour_50) ou dossiers d'images")
    p.add_argument("--groups", type=Path, default=Path("data/groups_multi"))
    p.add_argument("--sites", type=Path, default=Path("data/sites"))
    p.add_argument("--out", type=Path, default=Path("data/poses_multi"))
    p.add_argument("--seuil", type=float, default=4.0, help="seuil des doublons")
    p.add_argument("--retirer-mal-reliees", action="store_true",
                   help="refaire le calcul sans les vidéos mal reliées aux autres")
    add_options(p)
    args = p.parse_args()
    try:
        model = build(args)
    except ValueError as error:
        p.error(str(error))
    print(f"Modèle prêt : {model}")
    print(f"Entraînement : python -m urbankintsugi.train {model}")


if __name__ == "__main__":
    main()
