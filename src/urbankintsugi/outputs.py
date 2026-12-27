"""Garde-fou des dossiers de sortie : aucun outil ne doit effacer autre chose que ses résultats."""
import shutil
from pathlib import Path

MARKER = ".urbankintsugi"


def check_output(out: Path, sources, tool: str, legacy=None) -> None:
    """Refuse `out` s'il touche à une entrée, ou s'il contient autre chose qu'un résultat de `tool`.

    `legacy(out)` reconnaît un résultat produit avant l'ajout du fichier témoin.
    """
    target = out.resolve()
    for source in map(Path, sources):
        source = source.resolve()
        if target == source or target in source.parents or source in target.parents:
            raise ValueError(f"le dossier de sortie {out} doit être séparé de l'entrée {source}")
    if not out.exists():
        return
    if not out.is_dir():
        raise ValueError(f"{out} n'est pas un dossier")
    if not any(out.iterdir()):
        return
    marker = out / MARKER
    if marker.is_file():
        if marker.read_text(encoding="utf-8").strip() == tool:
            return
    elif legacy is not None and legacy(out):
        return
    raise ValueError(f"{out} contient déjà des fichiers qui ne sont pas un résultat de « {tool} » :"
                     " choisir un autre dossier de sortie")


def mark_output(out: Path, tool: str) -> None:
    (out / MARKER).write_text(f"{tool}\n", encoding="utf-8")


def reset_output(out: Path, sources, tool: str, legacy=None) -> None:
    """Vérifie `out`, puis le vide et le recrée."""
    check_output(out, sources, tool, legacy)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    mark_output(out, tool)
