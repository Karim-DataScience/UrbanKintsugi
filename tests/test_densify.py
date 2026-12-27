from urbankintsugi.densify import densify


def test_densify_removes_images_of_a_previous_run(tmp_path):
    src, group, out = tmp_path / "src", tmp_path / "group", tmp_path / "out"
    for folder in (src, group, out):
        folder.mkdir()
    for i in range(1, 5):
        (src / f"{i:04d}.jpg").write_bytes(b"x")
    (group / "video02_000000.jpg").write_bytes(b"x")
    (out / "video02_0009.jpg").write_bytes(b"x")
    assert densify(group, src, out, "video02", step=4, every=2) == 2
    assert sorted(p.name for p in out.iterdir()) == ["video02_0001.jpg", "video02_0003.jpg"]
