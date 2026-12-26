import cv2
import numpy as np
import pytest

from urbankintsugi.poses import neighbour_pairs, reconstruct, verdict


def render_views(folder, count=6):
    """Scène synthétique : un fond et deux panneaux texturés à des profondeurs différentes."""
    rng = np.random.default_rng(0)
    k = np.array([[700, 0, 320], [0, 700, 240], [0, 0, 1]], float)
    planes = []
    for depth, x, y, w, h in [(12, -7, -5, 14, 10), (9, -3, -1.5, 2.5, 3), (7, 0.5, -1, 2, 2)]:
        noise = rng.integers(0, 255, (int(h * 30), int(w * 30)), np.uint8)
        texture = cv2.resize(noise, None, fx=4, fy=4, interpolation=cv2.INTER_CUBIC)
        planes.append((depth, x, y, w, h, texture))
    for i in range(count):
        centre = np.array([-1.5 + 0.6 * i, 0.1 * (i % 2), 0.0])
        image = np.zeros((480, 640), np.uint8)
        for depth, x, y, w, h, texture in planes:
            th, tw = texture.shape
            to_world = np.array([[w / tw, 0, x], [0, h / th, y], [0, 0, depth]], float)
            to_world[:, 2] -= centre
            to_world[2, :2] = 0
            homography = k @ to_world
            warped = cv2.warpPerspective(texture, homography, (640, 480))
            mask = cv2.warpPerspective(np.full_like(texture, 255), homography, (640, 480))
            image[mask > 0] = warped[mask > 0]
        cv2.imwrite(str(folder / f"v_{i:06d}.jpg"), image)


def test_reconstruction_of_a_synthetic_scene(tmp_path):
    pytest.importorskip("pycolmap")
    images = tmp_path / "images"
    images.mkdir()
    render_views(images)
    metrics = reconstruct(images, tmp_path / "out")
    assert metrics["images_alignees"] >= 5
    assert metrics["erreur_reprojection"] < 2
    assert (tmp_path / "out" / "sparse" / "0" / "cameras.txt").is_file()


def test_verdict():
    assert "densifier" in verdict({"images_alignees": 17, "taux_alignement": 1.0})
    assert "faible" in verdict({"images_alignees": 40, "taux_alignement": 0.4})


def test_neighbour_pairs_keep_order_and_link_distant_images():
    names = [f"video02_{i}.jpg" for i in range(9990, 10030)]
    pairs = neighbour_pairs(names, window=2, anchor_every=10)
    assert ("video02_9999.jpg", "video02_10000.jpg") in pairs
    assert ("video02_9990.jpg", "video02_10029.jpg") in pairs
    assert len(pairs) == len(set(pairs)) < len(names) * (len(names) - 1) // 2


def test_reconstruction_with_neighbour_matching(tmp_path):
    pytest.importorskip("pycolmap")
    images = tmp_path / "images"
    images.mkdir()
    render_views(images)
    metrics = reconstruct(images, tmp_path / "out", match="voisins")
    assert metrics["images_alignees"] >= 5
    assert (tmp_path / "out" / "pairs.txt").is_file()


def test_reconstruction_with_global_mapper(tmp_path):
    pytest.importorskip("pycolmap")
    images = tmp_path / "images"
    images.mkdir()
    render_views(images)
    metrics = reconstruct(images, tmp_path / "out", mapper="global")
    assert metrics["images_alignees"] >= 5
    assert (tmp_path / "out" / "sparse" / "0" / "images.txt").is_file()


def test_several_attempts_keep_one_model(tmp_path, capsys):
    pytest.importorskip("pycolmap")
    images = tmp_path / "images"
    images.mkdir()
    render_views(images)
    metrics = reconstruct(images, tmp_path / "out", essais=2)
    assert metrics["images_alignees"] >= 5
    assert "essai 2/2" in capsys.readouterr().out
    assert not (tmp_path / "out" / "models").exists()
