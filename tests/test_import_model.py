import pytest
from test_poses import render_views

from urbankintsugi.import_model import import_model
from urbankintsugi.poses import reconstruct


def test_binary_model_is_converted_to_the_project_layout(tmp_path):
    pycolmap = pytest.importorskip("pycolmap")
    images = tmp_path / "images"
    images.mkdir()
    render_views(images)
    reconstruct(images, tmp_path / "poses")
    binary = tmp_path / "gluemap_aba"
    binary.mkdir()
    pycolmap.Reconstruction(str(tmp_path / "poses" / "sparse" / "0")).write_binary(str(binary))

    metrics = import_model(binary, images, tmp_path / "model")

    assert metrics["images_alignees"] >= 5
    assert (tmp_path / "model" / "sparse" / "0" / "images.txt").is_file()
    assert len(list((tmp_path / "model" / "images").iterdir())) == metrics["images_alignees"]
    with pytest.raises(ValueError):
        import_model(binary, images, images)
    with pytest.raises(ValueError):
        import_model(tmp_path / "absent", images, tmp_path / "model2")
    assert len(list(images.iterdir())) == 6
