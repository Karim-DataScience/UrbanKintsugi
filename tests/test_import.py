import cv2
import numpy as np

from urbankintsugi.import_frames import import_frames


def test_import_keeps_one_image_per_window(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    rng = np.random.default_rng(0)
    for i in range(8):
        cv2.imwrite(str(src / f"{i:04d}.jpg"), rng.integers(0, 255, (90, 160, 3), dtype=np.uint8))
    assert import_frames(src, tmp_path / "out", "lot", step=4) == 2
    assert (tmp_path / "out" / "lot_000001.jpg").exists()
