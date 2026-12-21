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
