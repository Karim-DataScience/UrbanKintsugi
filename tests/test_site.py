import argparse

import pytest

from urbankintsugi import site


def folder(path, *names):
    path.mkdir(parents=True)
    for name in names:
        (path / name).write_bytes(name.encode())
    return path


def options(tmp_path, **changes):
    values = {"name": "s", "sources": ["g1", "g2"], "groups": tmp_path / "groups",
              "sites": tmp_path / "sites", "out": tmp_path / "poses", "seuil": 4.0,
              "retirer_mal_reliees": True}
    return argparse.Namespace(**{**values, **changes})


def test_gather_merges_folders_and_protects_manual_ones(tmp_path):
    a = folder(tmp_path / "a", "x_1.jpg", "y_1.jpg")
    b = folder(tmp_path / "b", "x_1.jpg", "z_1.jpg")
    out = tmp_path / "site"

    assert site.gather([a, b], out) == 3
    assert site.gather([a], out) == 2
    manual = folder(tmp_path / "manual", "precious.jpg")
    with pytest.raises(ValueError):
        site.gather([a], manual)
    with pytest.raises(ValueError):
        site.gather([tmp_path / "absent"], out)
    assert (manual / "precious.jpg").exists()


def test_build_recomputes_without_weak_videos_then_cleans(tmp_path, monkeypatch):
    folder(tmp_path / "groups" / "g1", "a_1.jpg", "a_2.jpg", "a_3.jpg")
    folder(tmp_path / "groups" / "g2", "b_1.jpg")
    calls = []

    def fake_run(images, out, args):
        calls.append(sorted(p.name for p in images.glob("*.jpg")))
        first = len(calls) == 1
        return {"images_alignees": 3, "videos_mal_reliees": ["b"] if first else [],
                "cameras_aberrantes": 0 if first else 1}

    monkeypatch.setattr(site, "run", fake_run)
    monkeypatch.setattr(site, "dedup", lambda source, out, seuil: (
        site.without_videos(source, out, []), 0))
    monkeypatch.setattr(site, "clean", lambda model, out: {"cameras_retirees": 1})

    model = site.build(options(tmp_path))

    assert calls == [["a_1.jpg", "a_2.jpg", "a_3.jpg", "b_1.jpg"],
                     ["a_1.jpg", "a_2.jpg", "a_3.jpg"]]
    assert model == tmp_path / "poses" / "s_coeur_propre"
