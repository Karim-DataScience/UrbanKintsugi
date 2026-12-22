import pytest

from urbankintsugi.regroup import classify_with_cache
from urbankintsugi.tracking import log_run, summarize


def test_summarize():
    metrics = summarize({"jour_01": ["a", "b"], "nuit_01": ["c"]})
    assert metrics["groupes"] == 2
    assert metrics["images_jour"] == 2
    assert metrics["images_crepuscule"] == 0


def test_lights_are_classified_once(tmp_path):
    image = tmp_path / "a.jpg"
    image.write_bytes(b"x")
    classify_with_cache([image], tmp_path / "l.csv", lambda paths: {"a.jpg": "jour"})

    def never(paths):
        raise AssertionError("déjà classée")

    assert classify_with_cache([image], tmp_path / "l.csv", never) == {"a.jpg": "jour"}


def test_run_is_recorded(tmp_path, monkeypatch):
    mlflow = pytest.importorskip("mlflow")
    monkeypatch.chdir(tmp_path)
    assert log_run({"min_inliers": 80}, {"groupes": 3})
    runs = mlflow.search_runs(experiment_names=["regroup"])
    assert runs["metrics.groupes"].tolist() == [3]
