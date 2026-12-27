"""Pour un groupe, récupère plus d'images d'origine sur les mêmes plans."""
import argparse
import re
import shutil
from pathlib import Path

from .import_frames import list_images
from .outputs import check_output


def densify(group: Path, src: Path, out: Path, prefix: str, step=10, every=2) -> int:
    """`step` doit être la valeur utilisée à l'import ; `every` : une image d'origine sur N."""
    originals = list_images(src)
    pattern = re.compile(re.escape(prefix) + r"_(\d+)\.jpg")
    generated = re.compile(re.escape(prefix) + r"_.+\.(jpe?g|png)", re.IGNORECASE)
    check_output(out, [group, src], "densify",
                 legacy=lambda old: all(generated.fullmatch(p.name) for p in old.iterdir()))
    out.mkdir(parents=True, exist_ok=True)
    # dossier généré : les images d'un essai précédent fausseraient le score des poses
    for old in out.glob("*.jpg"):
        old.unlink()
    count = 0
    for image in sorted(group.iterdir()):
        match = pattern.fullmatch(image.name)
        if not match:
            continue
        start = int(match.group(1)) * step
        for original in originals[start:start + step:every]:
            shutil.copy2(original, out / f"{prefix}_{original.name}")
            count += 1
    return count


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("group", help="nom du groupe, par exemple jour_06")
    p.add_argument("--src", type=Path, required=True, help="dossier des images d'origine")
    p.add_argument("--groups", type=Path, default=Path("data/groups_light"))
    p.add_argument("--prefix", default="video02")
    p.add_argument("--step", type=int, default=10)
    p.add_argument("--every", type=int, default=2)
    args = p.parse_args()
    out = Path("data/postshot") / args.group
    try:
        count = densify(args.groups / args.group, args.src, out, args.prefix, args.step, args.every)
    except ValueError as error:
        p.error(str(error))
    print(f"{count} images dans {out}")


if __name__ == "__main__":
    main()
