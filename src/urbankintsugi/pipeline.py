"""Densifie un groupe puis calcule ses poses, en une commande."""
import argparse
from pathlib import Path

from .densify import densify
from .poses import add_options, run


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("group", nargs="+", help="noms de groupes, par exemple jour_06 jour_03")
    p.add_argument("--src", type=Path, required=True, help="dossier des images d'origine")
    p.add_argument("--groups", type=Path, default=Path("data/groups_light"))
    p.add_argument("--prefix", default="video02")
    p.add_argument("--step", type=int, default=10)
    p.add_argument("--every", type=int, default=2)
    p.add_argument("--out", type=Path, default=Path("data/poses_dense"))
    add_options(p)
    args = p.parse_args()
    for group in args.group:
        dense = Path("data/postshot") / group
        try:
            count = densify(args.groups / group, args.src, dense, args.prefix, args.step,
                            args.every)
            print(f"{count} images dans {dense}")
            run(dense, args.out / group, args)
        except ValueError as error:
            p.error(str(error))


if __name__ == "__main__":
    main()
