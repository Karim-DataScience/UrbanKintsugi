import cv2
import numpy as np
import pytest

from urbankintsugi.frames import extract
from urbankintsugi.grouping import group_images
from urbankintsugi.sources import load_sources


def write_video(path, frame, count=20):
    out = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), 10, (320, 240))
    for _ in range(count):
        out.write(frame)
    out.release()


def test_extract_keeps_one_sharp_frame_per_second(tmp_path):
    noise = np.random.default_rng(0).integers(0, 255, (240, 320, 3), dtype=np.uint8)
    write_video(tmp_path / "v.avi", noise)
    assert extract(tmp_path / "v.avi", tmp_path / "out") == 2


def test_extract_rejects_flat_frames(tmp_path):
    write_video(tmp_path / "v.avi", np.full((240, 320, 3), 128, np.uint8))
    assert extract(tmp_path / "v.avi", tmp_path / "out") == 0


def test_grouping_ignores_weak_matches():
    pairs = [("a", "b", 200), ("b", "c", 90), ("c", "piege", 12)]
    assert group_images(pairs) == [["a", "b", "c"]]


def test_manifest_requires_license(tmp_path):
    manifest = tmp_path / "s.yaml"
    manifest.write_text("videos:\n- {file: a.mp4, url: u, author: x}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="license"):
        load_sources(manifest)


def test_extract_uses_cache(tmp_path, capsys):
    noise = np.random.default_rng(0).integers(0, 255, (240, 320, 3), dtype=np.uint8)
    write_video(tmp_path / "v.avi", noise)
    first = extract(tmp_path / "v.avi", tmp_path / "out")
    assert extract(tmp_path / "v.avi", tmp_path / "out") == first
    assert "déjà extraite" in capsys.readouterr().out
