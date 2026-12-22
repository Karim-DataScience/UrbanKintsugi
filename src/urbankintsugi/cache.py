"""Cache des paires vérifiées : une paire n'est calculée qu'une fois."""
import csv
from pathlib import Path

FIELDS = ["image_a", "image_b", "size_a", "size_b", "inliers"]


def pair_key(frames: Path, a: str, b: str) -> tuple:
    """Le nom et la taille du fichier : une image remplacée est recalculée."""
    return a, b, (frames / a).stat().st_size, (frames / b).stat().st_size


def load_cache(path: Path) -> dict:
    if not path.is_file():
        return {}
    with open(path, encoding="utf-8") as f:
        return {(r["image_a"], r["image_b"], int(r["size_a"]), int(r["size_b"])): int(r["inliers"])
                for r in csv.DictReader(f)}


def adopt_previous(verified: Path, frames: Path, pairs, cache: dict) -> dict:
    """Reprend un ancien verified.csv, seulement pour les images plus anciennes que lui."""
    if not verified.is_file():
        return {}
    with open(verified, encoding="utf-8") as f:
        old = {(r["image_a"], r["image_b"]): int(r["inliers"]) for r in csv.DictReader(f)}
    date = verified.stat().st_mtime
    found = {}
    for a, b in pairs:
        if (a, b) in old and all((frames / n).stat().st_mtime <= date for n in (a, b)):
            key = pair_key(frames, a, b)
            if key not in cache:
                found[key] = old[a, b]
    return found


def append_cache(path: Path, entries: dict) -> None:
    if not entries:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    new = not path.is_file()
    with open(path, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if new:
            writer.writerow(FIELDS)
        writer.writerows((*key, value) for key, value in entries.items())


def verify_with_cache(frames: Path, pairs, cache_path: Path, verified: Path, matcher):
    """Retourne (a, b, inliers) pour toutes les paires ; sauvegarde toutes les 100 paires."""
    cache = load_cache(cache_path)
    adopted = adopt_previous(verified, frames, pairs, cache)
    append_cache(cache_path, adopted)
    cache.update(adopted)
    todo = [(a, b) for a, b in pairs if pair_key(frames, a, b) not in cache]
    print(f"{len(pairs) - len(todo)} paires en cache, {len(todo)} à calculer")
    buffer = {}
    try:
        for a, b, inliers in (matcher(frames, todo) if todo else ()):
            buffer[pair_key(frames, a, b)] = inliers
            if len(buffer) >= 100:
                append_cache(cache_path, buffer)
                cache.update(buffer)
                buffer = {}
    finally:
        append_cache(cache_path, buffer)
        cache.update(buffer)
    return [(a, b, cache[pair_key(frames, a, b)]) for a, b in pairs]
