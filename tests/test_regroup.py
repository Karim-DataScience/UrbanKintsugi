import numpy as np

from urbankintsugi.regroup import build_groups, is_fade


def test_fade_is_detected():
    blue = np.full((90, 160, 3), (190, 70, 30), np.uint8)
    noise = np.random.default_rng(0).integers(0, 255, (90, 160, 3), dtype=np.uint8)
    assert is_fade(blue)
    assert not is_fade(noise)


def test_day_and_night_are_never_merged():
    pairs = [("j1", "j2", 200), ("j2", "j3", 200), ("n1", "n2", 200), ("j3", "n1", 500)]
    lights = {"j1": "jour", "j2": "jour", "j3": "jour", "n1": "nuit", "n2": "nuit"}
    assert build_groups(pairs, lights, min_size=2) == {
        "jour_01": ["j1", "j2", "j3"], "nuit_01": ["n1", "n2"]}
