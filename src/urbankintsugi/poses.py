"""Poses caméra d'un groupe avec COLMAP, et score d'alignement."""
import argparse
import shutil
from pathlib import Path

from .tracking import log_run


def reconstruct(images: Path, out: Path, threads=8, max_size=1600) -> dict[str, float]:
    """Écrit out/images et out/sparse/0 (format COLMAP) ; retourne les mesures."""
    import pycolmap

    files = sorted(p for p in images.iterdir() if p.suffix.lower() in {".jpg", ".jpeg", ".png"})
    if len(files) < 3:
        raise ValueError(f"il faut au moins 3 images dans {images}")
    shutil.rmtree(out, ignore_errors=True)
    (out / "images").mkdir(parents=True)
    for path in files:
        shutil.copy2(path, out / "images" / path.name)
    database = out / "database.db"
    # sans limite, COLMAP traite une image par cœur en pleine taille et sature la mémoire
    options = pycolmap.FeatureExtractionOptions()
    options.num_threads = threads
    options.max_image_size = max_size
    pycolmap.extract_features(database, out / "images", extraction_options=options)
    pycolmap.match_exhaustive(database)
    (out / "models").mkdir()
    models = pycolmap.incremental_mapping(database, out / "images", out / "models")
    metrics = {"images": len(files), "images_alignees": 0, "taux_alignement": 0.0,
               "points_3d": 0, "erreur_reprojection": 0.0, "modeles": len(models)}
    if not models:
        return metrics
    best = max(models.values(), key=lambda m: m.num_reg_images())
    (out / "sparse" / "0").mkdir(parents=True)
    best.write_text(out / "sparse" / "0")
    metrics.update(images_alignees=best.num_reg_images(),
                   taux_alignement=best.num_reg_images() / len(files),
                   points_3d=best.num_points3D(),
                   erreur_reprojection=best.compute_mean_reprojection_error())
    return metrics


def verdict(metrics: dict) -> str:
    """Repère indicatif, à ajuster avec les rendus obtenus."""
    if metrics["images_alignees"] >= 30 and metrics["taux_alignement"] >= 0.8:
        return "bon candidat pour l'entraînement"
    if metrics["taux_alignement"] >= 0.8:
        return "bien aligné, mais peu d'images : densifier"
    return "alignement faible : groupe à revoir"


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("images", type=Path, nargs="+", help="un ou plusieurs dossiers d'images")
    p.add_argument("--out", type=Path, default=Path("data/poses"))
    p.add_argument("--threads", type=int, default=8, help="images traitées en parallèle")
    p.add_argument("--max-size", type=int, default=1600, help="taille d'image pour l'extraction")
    args = p.parse_args()
    for folder in args.images:
        out = args.out / folder.name
        metrics = reconstruct(folder, out, args.threads, args.max_size)
        print(f"{folder.name} : {metrics['images_alignees']}/{metrics['images']} images alignées, "
              f"{metrics['points_3d']} points, erreur {metrics['erreur_reprojection']:.2f} px")
        print(f"  {verdict(metrics)}")
        log_run({"groupe": folder.name}, metrics, experiment="poses")


if __name__ == "__main__":
    main()
