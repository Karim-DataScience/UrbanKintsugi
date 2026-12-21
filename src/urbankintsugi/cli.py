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
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    for entry in load_sources(args.manifest):
        n = extract(args.raw / entry["file"], args.out, every_s=args.every)
        print(f"{entry['file']} : {n} images")
