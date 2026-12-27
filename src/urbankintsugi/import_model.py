"""Convertit un modèle COLMAP calculé ailleurs (GLUEMAP...) au format du projet."""
import argparse
import shutil
from pathlib import Path

from .clean import find_outliers, read_images
from .diagnostic import weak_videos
from .outputs import reset_output
from .poses import verdict


def import_model(source: Path, images: Path, out: Path) -> dict:
    """`source` contient cameras, images et points3D (.bin ou .txt) ; écrit images et sparse/0."""
    import pycolmap

    if not source.is_dir() or not any(source.glob("images.*")):
        raise ValueError(f"aucun modèle COLMAP dans {source}")
    if not images.is_dir():
        raise ValueError(f"dossier d'images introuvable : {images}")
    model = pycolmap.Reconstruction(str(source))
    names = [image.name for image in model.images.values() if image.has_pose]
    if not names:
        raise ValueError(f"aucune image placée dans {source}")
    missing = [name for name in names if not (images / name).is_file()]
    if missing:
        raise ValueError(f"{len(missing)} images absentes de {images}, dont {missing[0]}")
    reset_output(out, [source, images], "import_model")
    (out / "images").mkdir()
    (out / "sparse" / "0").mkdir(parents=True)
    for name in names:
        (out / "images" / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(images / name, out / "images" / name)
    model.write_text(str(out / "sparse" / "0"))
    written = read_images(out / "sparse" / "0" / "images.txt")
    total = sum(p.suffix.lower() in {".jpg", ".jpeg", ".png"} for p in images.iterdir())
    return {"images": total, "images_alignees": len(names), "taux_alignement": len(names) / total,
            "points_3d": model.num_points3D(),
            "erreur_reprojection": model.compute_mean_reprojection_error(),
            "cameras_aberrantes": len(find_outliers(written)[0]),
            "videos_mal_reliees": weak_videos(written)}


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path, help="par exemple data/gluemap/essai/gluemap_aba")
    p.add_argument("--images", type=Path, required=True, help="images données à l'outil externe")
    p.add_argument("--out", type=Path, required=True, help="par exemple data/poses_multi/essai")
    args = p.parse_args()
    try:
        m = import_model(args.source, args.images, args.out)
    except ValueError as error:
        p.error(str(error))
    print(f"{m['images_alignees']}/{m['images']} images alignées, {m['points_3d']} points, "
          f"erreur {m['erreur_reprojection']:.2f} px")
    print(f"  {verdict(m)}")
    print(f"Modèle prêt : {args.out}")


if __name__ == "__main__":
    main()
