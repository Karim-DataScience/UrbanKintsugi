import argparse
from pathlib import Path

from .frames import extract
from .sources import load_sources


def main() -> None:
    p = argparse.ArgumentParser(prog="urbankintsugi")
    p.add_argument("--manifest", type=Path, default=Path("sources.yaml"))
    p.add_argument("--raw", type=Path, default=Path("data/raw"))
    p.add_argument("--out", type=Path, default=Path("data/frames"))
    p.add_argument("--every", type=float, default=1.0)
    p.add_argument("--force", action="store_true", help="refaire l'extraction")
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    for entry in load_sources(args.manifest):
        n = extract(args.raw / entry["file"], args.out, every_s=args.every, force=args.force)
        print(f"{entry['file']} : {n} images")
