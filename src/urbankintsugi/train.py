"""Entraîne les Gaussian Splats d'un modèle COLMAP avec Brush, et mesure le rendu."""
import argparse
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

from .outputs import reset_output
from .tracking import log_run

EVAL = re.compile(r"Eval iter (\d+): PSNR ([\d.]+), ssim ([\d.]+)")


def find_brush(path: Path | None) -> str:
    candidates = [path, os.environ.get("BRUSH_PATH"), Path("tools/brush/brush_app.exe")]
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            return str(Path(candidate).resolve())
    found = shutil.which("brush_app")
    if found:
        return found
    raise FileNotFoundError("brush_app introuvable : voir README, ou utiliser --brush")


def prepare(model: Path, dataset: Path) -> None:
    """Ne garde que images et sparse/0 : Brush ne doit pas lire un autre modèle du dossier."""
    if not (model / "sparse" / "0" / "images.txt").is_file() or not (model / "images").is_dir():
        raise FileNotFoundError(f"{model} doit contenir images et sparse/0")
    reset_output(dataset, [model], "train",
                 legacy=lambda folder: folder.name == "dataset"
                 and {p.name for p in folder.iterdir()} <= {"images", "sparse"})
    shutil.copytree(model / "images", dataset / "images")
    shutil.copytree(model / "sparse" / "0", dataset / "sparse" / "0")


def command(brush: str, dataset: Path, out: Path, args: argparse.Namespace) -> list[str]:
    return [brush, str(dataset.resolve()),
            "--total-steps", str(args.steps),
            "--max-splats", str(args.max_splats),
            "--max-resolution", str(args.max_resolution),
            "--eval-split-every", str(args.eval_split_every),
            "--eval-every", str(max(args.steps // 6, 1)),
            "--export-every", str(max(args.steps // 3, 1)),
            "--export-path", str(out.resolve())]


def train(cmd: list[str]) -> dict[str, float]:
    """Affiche la sortie de Brush et retient la dernière évaluation."""
    metrics: dict[str, float] = {}
    env = {**os.environ, "RUST_LOG": "info"}  # sans cela, Brush n'écrit pas les évaluations
    start = time.perf_counter()
    with subprocess.Popen(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          text=True, encoding="utf-8", errors="replace") as process:
        for line in process.stdout:
            match = EVAL.search(line)
            if match:
                metrics.update(psnr=float(match[2]), ssim=float(match[3]))
                print(f"étape {match[1]} : PSNR {float(match[2]):.2f}, SSIM {float(match[3]):.3f}",
                      flush=True)
            elif "Refine iter" in line or "Loaded dataset" in line or "rror" in line:
                print(line.rstrip(), flush=True)
    if process.returncode:
        raise RuntimeError(f"Brush s'est arrêté avec le code {process.returncode}")
    metrics["duree_min"] = (time.perf_counter() - start) / 60
    return metrics


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("model", type=Path, help="par exemple data/poses_multi/atlantis_propre")
    p.add_argument("--out", type=Path, help="par défaut : data/splats/<nom du modèle>")
    p.add_argument("--brush", type=Path, help="chemin de brush_app")
    p.add_argument("--steps", type=int, default=30000)
    p.add_argument("--max-splats", type=int, default=3_000_000)
    p.add_argument("--max-resolution", type=int, default=1920)
    p.add_argument("--eval-split-every", type=int, default=8,
                   help="une image sur N est mise de côté pour mesurer le rendu")
    args = p.parse_args()
    out = args.out or Path("data/splats") / args.model.name
    try:
        brush = find_brush(args.brush)
        prepare(args.model, out / "dataset")
    except (FileNotFoundError, ValueError) as error:
        p.error(str(error))
    metrics = train(command(brush, out / "dataset", out, args))
    exports = sorted(out.glob("*.ply"), key=lambda path: path.stat().st_mtime)
    if not exports:
        raise SystemExit("Aucun fichier .ply produit")
    print(f"Terminé en {metrics['duree_min']:.1f} min : {exports[-1]}")
    log_run({"modele": args.model.name, "steps": args.steps, "max_splats": args.max_splats,
             "max_resolution": args.max_resolution}, metrics, experiment="entrainement")


if __name__ == "__main__":
    main()
