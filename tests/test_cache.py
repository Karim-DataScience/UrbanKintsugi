from urbankintsugi.cache import verify_with_cache
from urbankintsugi.densify import densify


def test_pairs_are_computed_once(tmp_path):
    for name in ("a.jpg", "b.jpg", "c.jpg"):
        (tmp_path / name).write_bytes(name.encode())
    calls = []

    def matcher(frames, pairs):
        calls.append(list(pairs))
        for a, b in pairs:
            yield a, b, 99

    cache, verified = tmp_path / "cache.csv", tmp_path / "absent.csv"
    verify_with_cache(tmp_path, [("a.jpg", "b.jpg")], cache, verified, matcher)
    result = verify_with_cache(tmp_path, [("a.jpg", "b.jpg"), ("a.jpg", "c.jpg")],
                               cache, verified, matcher)
    assert calls == [[("a.jpg", "b.jpg")], [("a.jpg", "c.jpg")]]
    assert result == [("a.jpg", "b.jpg", 99), ("a.jpg", "c.jpg", 99)]


def test_previous_results_are_reused(tmp_path):
    for name in ("a.jpg", "b.jpg"):
        (tmp_path / name).write_bytes(b"x")
    verified = tmp_path / "verified.csv"
    verified.write_text("image_a,image_b,inliers\na.jpg,b.jpg,70\n", encoding="utf-8")

    def matcher(frames, pairs):
        raise AssertionError("ne doit pas recalculer")

    result = verify_with_cache(tmp_path, [("a.jpg", "b.jpg")], tmp_path / "c.csv",
                               verified, matcher)
    assert result == [("a.jpg", "b.jpg", 70)]


def test_densify_takes_the_matching_window(tmp_path):
    src, group = tmp_path / "src", tmp_path / "group"
    src.mkdir()
    group.mkdir()
    for i in range(1, 31):
        (src / f"{i:04d}.jpg").write_bytes(b"x")
    (group / "video02_000001.jpg").write_bytes(b"x")
    assert densify(group, src, tmp_path / "out", "video02", step=10, every=5) == 2
    assert sorted(p.name for p in (tmp_path / "out").iterdir()) == [
        "video02_0011.jpg", "video02_0016.jpg"]
