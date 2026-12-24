from urbankintsugi.clean import clean, read_images


def test_clean_removes_far_camera_and_its_points(tmp_path):
    model = tmp_path / "model"
    sparse = model / "sparse" / "0"
    sparse.mkdir(parents=True)
    (model / "images").mkdir()
    cameras, images = [], []
    for i, x in enumerate([0, 1, 2, 3, 10000], 1):
        (model / "images" / f"v_{i}.jpg").write_bytes(b"x")
        cameras.append(f"{i} SIMPLE_RADIAL 10 10 8 5 5 0")
        seen = "1 1 7 2 2 8" if i < 5 else "1 1 8"
        images += [f"{i} 1 0 0 0 {-x} 0 0 {i} v_{i}.jpg", seen]
    (sparse / "cameras.txt").write_text("# c\n" + "\n".join(cameras) + "\n", encoding="utf-8")
    (sparse / "images.txt").write_text("# i\n" + "\n".join(images) + "\n", encoding="utf-8")
    points = ["7 1 0 5 9 9 9 0.1 1 0 2 0", "8 10000 0 5 9 9 9 0.1 5 0 1 1"]
    (sparse / "points3D.txt").write_text("\n".join(points) + "\n", encoding="utf-8")

    result = clean(model, tmp_path / "out")

    assert result == {"images": 4, "cameras_retirees": 1, "points": 1, "points_retires": 1}
    kept = read_images(tmp_path / "out" / "sparse" / "0" / "images.txt")
    assert [pose[9] for pose, _ in kept] == ["v_1.jpg", "v_2.jpg", "v_3.jpg", "v_4.jpg"]
    assert kept[0][1][-1] == "-1"
    assert not (tmp_path / "out" / "images" / "v_5.jpg").exists()
