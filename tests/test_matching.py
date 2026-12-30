import cv2
import numpy as np
import pytest

from urbankintsugi import matching
from urbankintsugi.poses import reconstruct


def scene(names, points=400):
    """Points 3D au hasard vus par des caméras décalées : projections exactes."""
    rng = np.random.default_rng(0)
    world = rng.uniform([-4, -3, 8], [4, 3, 14], (points, 3))
    keypoints = {}
    for i, name in enumerate(names):
        seen = world - [-1.5 + 0.6 * i, 0.1 * (i % 2), 0]
        pixels = 768 * seen[:, :2] / seen[:, 2:] + [320, 240]  # focale par défaut de COLMAP
        logo = [[20, 20], [40, 20]]  # immobile d'une image à l'autre
        keypoints[name] = np.vstack([pixels, logo]) - 0.5
    return keypoints


@pytest.mark.parametrize("match", ["toutes", "voisins"])
def test_reconstruction_from_imported_matches(tmp_path, monkeypatch, match):
    pytest.importorskip("pycolmap")
    (tmp_path / "images").mkdir()
    names = [f"v_{i:06d}.jpg" for i in range(6)]
    for name in names:
        cv2.imwrite(str(tmp_path / "images" / name), np.zeros((480, 640), np.uint8))
    written = []

    def fake(images, wanted, max_size):
        keypoints = scene(wanted)

        def pairs(a, b):
            written.append((a, b))
            return np.repeat(np.arange(402)[:, None], 2, axis=1)

        return keypoints, pairs

    monkeypatch.setattr(matching, "aliked_lightglue", fake)
    metrics = reconstruct(tmp_path / "images", tmp_path / "out", match=match, traits="aliked")

    assert len(written) == 15
    assert metrics["images_alignees"] == 6
    assert metrics["points_3d"] >= 350
    assert metrics["erreur_reprojection"] < 0.5
