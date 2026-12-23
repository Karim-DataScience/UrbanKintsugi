import cv2
import numpy as np

from urbankintsugi.verify import count_inliers, export_groups, unique_pairs


def project(points, shift):
    p = points + np.array(shift)
    return (800 * p[:, :2] / p[:, 2:] + 400).astype(np.float32)


def test_unique_pairs_ignores_direction():
    rows = [{"image_a": "a", "image_b": "b"}, {"image_a": "b", "image_b": "a"}]
    assert unique_pairs(rows) == [("a", "b")]


def test_consistent_views_give_many_inliers():
    points = np.random.default_rng(0).uniform([-2, -2, 6], [2, 2, 10], (200, 3))
    assert count_inliers(project(points, [0, 0, 0]), project(points, [-1, 0.2, 0.3])) > 150


def test_static_overlay_is_ignored():
    logo = np.random.default_rng(1).uniform(0, 800, (100, 2)).astype(np.float32)
    assert count_inliers(logo, logo.copy()) == 0


def test_export_groups(tmp_path):
    (tmp_path / "frames").mkdir()
    (tmp_path / "frames" / "a.jpg").write_bytes(b"x")
    export_groups([["a.jpg"]], tmp_path / "frames", tmp_path / "groups")
    assert (tmp_path / "groups" / "groupe_01" / "a.jpg").exists()


def test_degenerate_pair_counts_as_no_match(monkeypatch):
    def fail(*args):
        raise cv2.error("!model.empty()")

    monkeypatch.setattr(cv2, "findFundamentalMat", fail)
    pts = np.random.default_rng(0).uniform(0, 500, (50, 2)).astype(np.float32)
    assert count_inliers(pts, pts + 10) == 0
