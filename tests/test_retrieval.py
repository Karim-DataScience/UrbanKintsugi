import numpy as np

from urbankintsugi.retrieval import top_matches, video_and_index, write_report


def test_video_and_index():
    assert video_and_index("dubai_01_000042.jpg") == ("dubai_01", 42)


def test_temporal_neighbours_are_skipped():
    names = ["v_000000.jpg", "v_000001.jpg", "v_000050.jpg", "w_000000.jpg"]
    d = np.array([[1, 0], [1, 0], [0.8, 0.6], [0.6, 0.8]], dtype=float)
    found = [n for n, _ in top_matches(names, d, k=2)["v_000000.jpg"]]
    assert found == ["v_000050.jpg", "w_000000.jpg"]


def test_report_links_to_frames(tmp_path):
    out = tmp_path / "retrieval"
    out.mkdir()
    write_report({"v_000000.jpg": [("v_000050.jpg", 0.8)]}, tmp_path / "frames", out)
    assert "../frames/v_000050.jpg" in (out / "planche.html").read_text(encoding="utf-8")


def test_near_duplicates_of_one_video_do_not_evict_the_others():
    """Défaut 3 de l'audit."""
    names = [f"v_{i * 100:06d}.jpg" for i in range(8)] + ["w_000000.jpg", "x_000000.jpg"]
    d = np.array([[1, 0]] * 8 + [[0.6, 0.8], [0.5, 0.866]], dtype=float)
    old = [n for n, _ in top_matches(names, d, k=5, per_source=0)[names[0]]]
    new = [n for n, _ in top_matches(names, d, k=5, per_source=1)[names[0]]]
    assert all(n.startswith("v_") for n in old)
    assert new == old + ["w_000000.jpg", "x_000000.jpg"]


def test_photos_with_close_numbers_are_compared():
    """Défaut 7 : l'écart temporel ne vaut que pour les vidéos."""
    names = ["photo_burj_000000.jpg", "photo_burj_000001.jpg", "photo_000000.jpg",
             "photo_000001.jpg"]
    d = np.array([[1, 0], [1, 0], [0, 1], [0, 1]], dtype=float)
    matches = top_matches(names, d, k=1, per_source=0)
    assert matches[names[0]][0][0] == names[1]
    assert matches[names[2]][0][0] == names[3]


def test_image_without_number_does_not_crash():
    """Défaut 8."""
    assert video_and_index("IMG.jpg") == ("sans_numero", None)
    assert video_and_index("vue_du_port.jpg") == ("sans_numero", None)
    names = ["vue.jpg", "port.jpg", "v_000000.jpg"]
    matches = top_matches(names, np.eye(3), k=5, per_source=1)
    assert sorted(n for n, _ in matches["vue.jpg"]) == ["port.jpg", "v_000000.jpg"]


def test_only_one_video_image_in_step_searches_other_sources():
    names = ["v_000000.jpg", "v_000001.jpg", "w_000001.jpg", "photo_a_000001.jpg"]
    matches = top_matches(names, np.eye(4), k=0, per_source=1, step=5)
    assert len(matches["v_000000.jpg"]) == 2
    assert matches["v_000001.jpg"] == []
    assert len(matches["photo_a_000001.jpg"]) == 2
