"""Poses caméra d'un groupe avec COLMAP, et score d'alignement."""
import argparse
import itertools
import re
import shutil
import time
from pathlib import Path

from .clean import find_outliers, read_images
from .diagnostic import weak_videos
from .matching import fill_database
from .outputs import reset_output
from .tracking import log_run


def natural_key(name: str) -> list:
    """video02_2000 avant video02_10000."""
    return [int(part) if part.isdigit() else part for part in re.split(r"(\d+)", name)]


def neighbour_pairs(names: list[str], window=10, anchor_every=5) -> list[tuple[str, str]]:
    """Voisines dans le temps, plus des images repères comparées à toutes les autres.

    Les repères relient des passages éloignés ou des vidéos différentes.
    """
    names = sorted(names, key=natural_key)
    pairs = set()
    for i in range(len(names)):
        pairs.update((i, j) for j in range(i + 1, min(i + window + 1, len(names))))
    for anchor in range(0, len(names), anchor_every):
        pairs.update((min(anchor, j), max(anchor, j)) for j in range(len(names)) if j != anchor)
    return [(names[i], names[j]) for i, j in sorted(pairs)]


def healthy_cameras(model, folder: Path) -> int:
    """Caméras alignées qui ne sont pas très loin du reste de la scène."""
    folder = folder / "text"
    folder.mkdir()
    model.write_text(folder)
    return model.num_reg_images() - len(find_outliers(read_images(folder / "images.txt"))[0])


def reconstruct(images: Path, out: Path, threads=8, max_size=1600,
                match="toutes", mapper="incremental", essais=1,
                traits="sift") -> dict[str, float]:
    """Écrit out/images et out/sparse/0 (format COLMAP) ; retourne les mesures."""
    import pycolmap

    files = sorted(p for p in images.iterdir() if p.suffix.lower() in {".jpg", ".jpeg", ".png"})
    if len(files) < 3:
        raise ValueError(f"il faut au moins 3 images dans {images}")
    reset_output(out, [images], "poses", legacy=lambda folder: (folder / "database.db").is_file())
    (out / "images").mkdir()
    for path in files:
        shutil.copy2(path, out / "images" / path.name)
    database = out / "database.db"
    if traits == "aliked":
        names = sorted((path.name for path in files), key=natural_key)
        pairs = (neighbour_pairs(names) if match == "voisins"
                 else list(itertools.combinations(names, 2)))
        fill_database(database, out / "images", pairs, max_size)
    else:
        # sans limite, COLMAP traite une image par cœur en pleine taille et sature la mémoire
        options = pycolmap.FeatureExtractionOptions()
        options.num_threads = threads
        options.max_image_size = max_size
        pycolmap.extract_features(database, out / "images", extraction_options=options)
        if match == "voisins":
            pairs = neighbour_pairs([path.name for path in files])
            (out / "pairs.txt").write_text("".join(f"{a} {b}\n" for a, b in pairs), encoding="utf-8")
            pairing = pycolmap.ImportedPairingOptions()
            pairing.match_list_path = out / "pairs.txt"
            pycolmap.match_image_pairs(database, pairing_options=pairing)
        else:
            pycolmap.match_exhaustive(database)
    models = []
    for attempt in range(essais):
        target = out / "models" / str(attempt)
        target.mkdir(parents=True)
        if mapper == "global":
            # estime les focales à partir des paires avant de placer toutes les caméras d'un coup
            pycolmap.calibrate_view_graph(database)
            found = pycolmap.global_mapping(database, out / "images", target)
        else:
            settings = pycolmap.IncrementalPipelineOptions()
            if essais > 1:
                settings.random_seed = attempt
            found = pycolmap.incremental_mapping(database, out / "images", target,
                                                 options=settings)
        if found:
            candidate = max(found.values(), key=lambda m: m.num_reg_images())
            healthy = healthy_cameras(candidate, target)
            if essais > 1:
                print(f"essai {attempt + 1}/{essais} : {candidate.num_reg_images()} alignées, "
                      f"{healthy} bien placées", flush=True)
            models.append((healthy, candidate.num_reg_images(), attempt, candidate, len(found)))
    metrics = {"images": len(files), "images_alignees": 0, "taux_alignement": 0.0,
               "points_3d": 0, "erreur_reprojection": 0.0, "modeles": 0}
    if not models:
        return metrics
    best, metrics["modeles"] = max(models, key=lambda m: m[:2])[3:]
    (out / "sparse" / "0").mkdir(parents=True)
    best.write_text(out / "sparse" / "0")
    # les modèles intermédiaires pourraient être lus à la place de sparse/0 par un autre outil
    shutil.rmtree(out / "models")
    written = read_images(out / "sparse" / "0" / "images.txt")
    metrics.update(images_alignees=best.num_reg_images(),
                   taux_alignement=best.num_reg_images() / len(files),
                   points_3d=best.num_points3D(),
                   erreur_reprojection=best.compute_mean_reprojection_error(),
                   cameras_aberrantes=len(find_outliers(written)[0]),
                   videos_mal_reliees=weak_videos(written))
    return metrics


def verdict(metrics: dict) -> str:
    """Repère indicatif, à ajuster avec les rendus obtenus."""
    if metrics.get("cameras_aberrantes"):
        return (f"géométrie suspecte : {metrics['cameras_aberrantes']} caméras très éloignées, "
                "lancer urbankintsugi.clean")
    if metrics.get("videos_mal_reliees"):
        return ("vidéos mal reliées aux autres : "
                f"{', '.join(metrics['videos_mal_reliees'])}, vérifier le rendu")
    if metrics["images_alignees"] >= 30 and metrics["taux_alignement"] >= 0.8:
        return "bon candidat pour l'entraînement"
    if metrics["taux_alignement"] >= 0.8:
        return "bien aligné, mais peu d'images : densifier"
    return "alignement faible : groupe à revoir"


def add_options(p: argparse.ArgumentParser) -> None:
    p.add_argument("--threads", type=int, default=8, help="images traitées en parallèle")
    p.add_argument("--max-size", type=int, default=1600, help="taille d'image pour l'extraction")
    p.add_argument("--traits", choices=["sift", "aliked"], default="sift",
                   help="aliked : ALIKED + LightGlue (PyTorch), pour les grands écarts de vue")
    p.add_argument("--match", choices=["toutes", "voisins"], default="toutes",
                   help="voisins : moins de paires comparées, plus rapide")
    p.add_argument("--mapper", choices=["incremental", "global"], default="incremental",
                   help="global : place les caméras d'un coup, plus rapide, à comparer")
    p.add_argument("--essais", type=int, default=1,
                   help="refait le placement N fois et garde le meilleur")


def run(folder: Path, out: Path, args: argparse.Namespace) -> dict:
    start = time.perf_counter()
    metrics = reconstruct(folder, out, args.threads, args.max_size, args.match, args.mapper,
                          args.essais, args.traits)
    metrics["duree_min"] = (time.perf_counter() - start) / 60
    print(f"{folder.name} : {metrics['images_alignees']}/{metrics['images']} images alignées, "
          f"{metrics['points_3d']} points, erreur {metrics['erreur_reprojection']:.2f} px, "
          f"{metrics['duree_min']:.1f} min")
    print(f"  {verdict(metrics)}")
    logged = {**metrics, "videos_mal_reliees": len(metrics.get("videos_mal_reliees", []))}
    log_run({"groupe": folder.name, "match": args.match, "mapper": args.mapper,
             "traits": args.traits,
             "essais": args.essais}, logged,
            experiment="poses")
    return metrics


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("images", type=Path, nargs="+", help="un ou plusieurs dossiers d'images")
    p.add_argument("--out", type=Path, default=Path("data/poses"))
    add_options(p)
    args = p.parse_args()
    for folder in args.images:
        suffix = "_global" if args.mapper == "global" else ""
        try:
            run(folder, args.out / (folder.name + suffix), args)
        except ValueError as error:
            p.error(str(error))


if __name__ == "__main__":
    main()
