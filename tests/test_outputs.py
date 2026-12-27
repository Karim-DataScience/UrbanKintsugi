"""Aucune commande ne doit effacer ses entrées ni des fichiers qu'elle n'a pas produits."""
import sys

import pytest

from urbankintsugi import clean, densify, outputs, poses, regroup, site, train, verify


def folder(path, *names):
    path.mkdir(parents=True, exist_ok=True)
    for name in names:
        (path / name).write_bytes(b"precieux")
    return path


def snapshot(root):
    return sorted((p.relative_to(root).as_posix(), p.read_bytes())
                  for p in root.rglob("*") if p.is_file())


def test_refuses_input_parent_child_and_foreign_folder(tmp_path):
    source = folder(tmp_path / "data" / "images", "a.jpg")
    other = folder(tmp_path / "other", "b.jpg")
    for out in (source, source.parent, source / "sortie", other, other / "b.jpg"):
        with pytest.raises(ValueError):
            outputs.reset_output(out, [source], "essai")
    assert snapshot(tmp_path) == [("data/images/a.jpg", b"precieux"),
                                  ("other/b.jpg", b"precieux")]


def test_only_the_same_tool_can_replace_its_result(tmp_path):
    out = tmp_path / "out"
    outputs.reset_output(out, [], "poses")
    (out / "resultat").write_bytes(b"x")
    with pytest.raises(ValueError):
        outputs.reset_output(out, [], "verify", legacy=lambda old: True)
    outputs.reset_output(out, [], "poses")
    assert [p.name for p in out.iterdir()] == [outputs.MARKER]


def test_poses_out_as_parent_of_images_keeps_the_images(tmp_path, monkeypatch):
    """Défaut 1 de l'audit, par la ligne de commande."""
    images = folder(tmp_path / "sites" / "bat", "v_1.jpg", "v_2.jpg", "v_3.jpg")
    monkeypatch.setitem(sys.modules, "pycolmap", type(sys)("pycolmap"))
    monkeypatch.setattr(sys, "argv", ["poses", str(images), "--out", str(images.parent)])
    before = snapshot(tmp_path)
    with pytest.raises(SystemExit):
        poses.main()
    assert snapshot(tmp_path) == before


def test_verify_and_clean_and_train_keep_their_inputs(tmp_path):
    frames = folder(tmp_path / "frames", "a.jpg")
    model = folder(tmp_path / "dataset" / "images", "v.jpg").parent
    folder(model / "sparse" / "0", "images.txt", "cameras.txt", "points3D.txt")
    for name in ("images.txt", "cameras.txt", "points3D.txt"):
        (model / "sparse" / "0" / name).write_text("")
    mine = folder(tmp_path / "mine", "notes.txt")
    before = snapshot(tmp_path)

    for out in (frames, tmp_path, mine):
        with pytest.raises(ValueError):
            verify.export_groups([["a.jpg"]], frames, out)
    for out in (tmp_path, mine):
        with pytest.raises(ValueError):
            clean.clean(model, out)
    with pytest.raises(ValueError):
        train.prepare(model, model)
    assert snapshot(tmp_path) == before


def test_regroup_refuses_before_any_computation(tmp_path, monkeypatch):
    frames = folder(tmp_path / "frames", "a.jpg")
    monkeypatch.setattr(sys, "argv", ["regroup", "--frames", str(frames), "--out", str(frames),
                                      "--verified", str(tmp_path / "absent.csv")])
    with pytest.raises(SystemExit):
        regroup.main()
    assert (frames / "a.jpg").exists()


def test_site_and_densify_keep_their_inputs(tmp_path):
    group = folder(tmp_path / "group", "video02_000000.jpg")
    (group / "sources.txt").write_text("ancien")  # ancien résultat de `site`, repris comme entrée
    src = folder(tmp_path / "src", "0001.jpg")
    manual = folder(tmp_path / "manual", "precious.jpg")
    before = snapshot(tmp_path)

    with pytest.raises(ValueError):
        site.gather([group], group)
    with pytest.raises(ValueError):
        site.without_videos(group, manual, [])
    for out in (group, src, manual):
        with pytest.raises(ValueError):
            densify.densify(group, src, out, "video02")
    assert snapshot(tmp_path) == before


def test_results_made_before_the_marker_are_still_replaced(tmp_path):
    frames = folder(tmp_path / "frames", "a.jpg")
    groups = folder(tmp_path / "groups", "groupes.html")
    verify.export_groups([["a.jpg"]], frames, groups)
    assert (groups / "groupe_01" / "a.jpg").exists()
