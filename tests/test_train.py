import sys

import pytest

from urbankintsugi.train import prepare, train


def test_dataset_contains_only_the_chosen_model(tmp_path):
    model = tmp_path / "model"
    for folder in ("images", "sparse/0", "models/0"):
        (model / folder).mkdir(parents=True)
    (model / "sparse" / "0" / "images.txt").write_text("")
    (model / "models" / "0" / "cameras.bin").write_bytes(b"autre")

    prepare(model, tmp_path / "dataset")

    assert (tmp_path / "dataset" / "sparse" / "0" / "images.txt").is_file()
    assert not list((tmp_path / "dataset").rglob("cameras.bin"))
    with pytest.raises(FileNotFoundError):
        prepare(tmp_path / "vide", tmp_path / "dataset2")


def test_reads_the_last_evaluation_and_reports_failure():
    script = ("print('[INFO] Eval iter 5: PSNR 20.5, ssim 0.71');"
              "print('[INFO] Eval iter 10: PSNR 23.25, ssim 0.8')")

    metrics = train([sys.executable, "-c", script])

    assert (metrics["psnr"], metrics["ssim"]) == (23.25, 0.8)
    with pytest.raises(RuntimeError):
        train([sys.executable, "-c", "raise SystemExit(3)"])
