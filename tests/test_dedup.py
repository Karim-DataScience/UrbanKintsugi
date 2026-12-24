import cv2
import numpy as np
import pytest

from urbankintsugi.dedup import dedup


def picture(seed):
    blocks = np.random.default_rng(seed).integers(40, 200, (9, 16, 3), np.uint8)
    return cv2.resize(blocks, (320, 180), interpolation=cv2.INTER_NEAREST)


def write(folder, name, image):
    folder.mkdir(exist_ok=True)
    cv2.imwrite(str(folder / name), image)


def test_keeps_first_of_near_identical_images(tmp_path):
    source = tmp_path / "site"
    write(source, "v_2.png", picture(1))
    write(source, "v_10.png", picture(1) + 10)  # même vue, un peu plus claire
    write(source, "v_11.png", picture(2))
    out = tmp_path / "site_uniques"

    assert dedup(source, out) == (2, 1)
    assert sorted(p.name for p in out.glob("*.png")) == ["v_11.png", "v_2.png"]
    assert "v_10.png,v_2.png" in (out / "doublons.csv").read_text(encoding="utf-8")
    assert len(list(source.iterdir())) == 3


def test_second_run_replaces_previous_output(tmp_path):
    source = tmp_path / "site"
    write(source, "a.png", picture(1))
    write(source, "b.png", picture(2))
    out = tmp_path / "out"
    dedup(source, out)

    assert dedup(source, out, threshold=200) == (1, 1)
    assert [p.name for p in out.glob("*.png")] == ["a.png"]


def test_refuses_to_overwrite_other_images(tmp_path):
    source, other = tmp_path / "site", tmp_path / "other"
    write(source, "a.png", picture(1))
    write(other, "precious.png", picture(3))

    for out in (source, tmp_path, other):
        with pytest.raises(ValueError):
            dedup(source, out)
    assert (other / "precious.png").exists()
