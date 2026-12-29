import csv

import numpy as np
import pytest

from urbankintsugi.nommer import name_groups, vote


def test_a_name_needs_a_majority():
    names = ["A", "B"]  # la 3e colonne représente les « autres »
    mostly_a = np.array([[.8, .1, .1]] * 3 + [[.1, .1, .8]])
    split = np.array([[.8, .1, .1], [.1, .8, .1]])
    other = np.array([[.1, .1, .8]] * 2)
    assert vote(mostly_a, names) == ("A", "A", 0.75)
    assert vote(split, names) == ("inconnu", "A", 0.5)
    assert vote(other, names) == ("inconnu", "", 0.0)


def test_report_is_written_without_touching_groups(tmp_path):
    for group, count in (("jour_02", 3), ("jour_10", 30)):
        (tmp_path / "groups" / group).mkdir(parents=True)
        for i in range(count):
            (tmp_path / "groups" / group / f"v_{i:03d}.jpg").write_bytes(b"x")
    seen = []

    def scorer(paths):
        seen.append(len(paths))
        return np.tile([0.9, 0.1], (len(paths), 1))

    rows = name_groups(tmp_path / "groups", tmp_path / "noms", [{"name": "Tour & Co"}], scorer)
    assert seen == [3, 20]
    assert [r["groupe"] for r in rows] == ["jour_02", "jour_10"]
    with open(tmp_path / "noms" / "noms.csv", encoding="utf-8") as f:
        assert next(csv.DictReader(f))["nom"] == "Tour & Co"
    page = (tmp_path / "noms" / "noms.html").read_text(encoding="utf-8")
    assert "Tour &amp; Co" in page and 'src="../groups/jour_02/v_000.jpg"' in page
    assert len(list((tmp_path / "groups" / "jour_10").iterdir())) == 30
    with pytest.raises(ValueError):
        name_groups(tmp_path / "groups", tmp_path / "groups", [{"name": "A"}], scorer)
