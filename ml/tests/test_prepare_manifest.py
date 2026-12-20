import csv
from pathlib import Path

import pytest
from PIL import Image

from ml.prepare_manifest import ManifestError, validate_manifest


REGISTRY = Path(__file__).parents[1] / "dataset_sources.csv"


def write_manifest(path, rows):
    columns = [
        "image_path", "crop", "condition", "source_id",
        "source_image_id", "group_id", "split",
    ]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def make_image(path, color):
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (40, 40), color).save(path, format="JPEG")


def row(image_path, image_id, group_id, split):
    return {
        "image_path": image_path,
        "crop": "Groundnut",
        "condition": "Early_leaf_spot",
        "source_id": "groundnut_koppal",
        "source_image_id": image_id,
        "group_id": group_id,
        "split": split,
    }


def test_manifest_validation_creates_class_labels_and_hashes(tmp_path):
    root = tmp_path / "data"
    make_image(root / "train.jpg", (10, 20, 30))
    make_image(root / "val.jpg", (20, 30, 40))
    make_image(root / "test.jpg", (30, 40, 50))
    manifest = tmp_path / "manifest.csv"
    write_manifest(manifest, [
        row("train.jpg", "img-1", "plant-1", "train"),
        row("val.jpg", "img-2", "plant-2", "val"),
        row("test.jpg", "img-3", "plant-3", "test"),
    ])

    result = validate_manifest(manifest, root, REGISTRY, commercial_use=True)

    assert len(result) == 3
    assert result[0]["class_label"] == "Groundnut::Early_leaf_spot"
    assert len(result[0]["sha256"]) == 64
    assert result[0]["license_id"] == "CC-BY-4.0"
    assert result[0]["commercial_use_status"] == "allowed_with_attribution"


def test_manifest_rejects_same_plant_group_in_multiple_splits(tmp_path):
    root = tmp_path / "data"
    make_image(root / "train.jpg", (10, 20, 30))
    make_image(root / "test.jpg", (30, 40, 50))
    manifest = tmp_path / "manifest.csv"
    write_manifest(manifest, [
        row("train.jpg", "img-1", "same-plant", "train"),
        row("test.jpg", "img-2", "same-plant", "test"),
        row("val.jpg", "img-3", "other-plant", "val"),
    ])
    make_image(root / "val.jpg", (40, 50, 60))

    with pytest.raises(ManifestError, match="appears in both"):
        validate_manifest(manifest, root, REGISTRY)


def test_commercial_training_rejects_share_alike_dataset_without_review(tmp_path):
    root = tmp_path / "data"
    make_image(root / "train.jpg", (10, 20, 30))
    make_image(root / "val.jpg", (20, 30, 40))
    make_image(root / "test.jpg", (30, 40, 50))
    manifest = tmp_path / "manifest.csv"
    rows = [
        row("train.jpg", "img-1", "plant-1", "train"),
        row("val.jpg", "img-2", "plant-2", "val"),
        row("test.jpg", "img-3", "plant-3", "test"),
    ]
    for item in rows:
        item["source_id"] = "plantvillage"
    write_manifest(manifest, rows)

    with pytest.raises(ManifestError, match="not cleared for commercial training"):
        validate_manifest(manifest, root, REGISTRY, commercial_use=True)


def test_manifest_rejects_exact_duplicate_image_files(tmp_path):
    root = tmp_path / "data"
    make_image(root / "first.jpg", (10, 20, 30))
    (root / "second.jpg").write_bytes((root / "first.jpg").read_bytes())
    make_image(root / "val.jpg", (20, 30, 40))
    make_image(root / "test.jpg", (30, 40, 50))
    manifest = tmp_path / "manifest.csv"
    write_manifest(manifest, [
        row("first.jpg", "img-1", "plant-1", "train"),
        row("second.jpg", "img-2", "plant-2", "train"),
        row("val.jpg", "img-3", "plant-3", "val"),
        row("test.jpg", "img-4", "plant-4", "test"),
    ])

    with pytest.raises(ManifestError, match="exact duplicate image"):
        validate_manifest(manifest, root, REGISTRY)


def test_manifest_rejects_paths_outside_dataset_root(tmp_path):
    root = tmp_path / "data"
    root.mkdir()
    outside = tmp_path / "outside.jpg"
    make_image(outside, (10, 20, 30))
    manifest = tmp_path / "manifest.csv"
    write_manifest(manifest, [
        row("../outside.jpg", "img-1", "plant-1", "train"),
        row("../outside.jpg", "img-2", "plant-2", "val"),
        row("../outside.jpg", "img-3", "plant-3", "test"),
    ])

    with pytest.raises(ManifestError, match="escapes the dataset directory"):
        validate_manifest(manifest, root, REGISTRY)


def test_commercial_training_rejects_plantdoc_pending_rights_review(tmp_path):
    root = tmp_path / "data"
    make_image(root / "train.jpg", (10, 20, 30))
    make_image(root / "val.jpg", (20, 30, 40))
    make_image(root / "test.jpg", (30, 40, 50))
    manifest = tmp_path / "manifest.csv"
    rows = [
        row("train.jpg", "img-1", "plant-1", "train"),
        row("val.jpg", "img-2", "plant-2", "val"),
        row("test.jpg", "img-3", "plant-3", "test"),
    ]
    for item in rows:
        item["source_id"] = "plantdoc"
    write_manifest(manifest, rows)

    with pytest.raises(ManifestError, match="not cleared for commercial training"):
        validate_manifest(manifest, root, REGISTRY, commercial_use=True)


def test_same_group_id_in_different_sources_is_scoped_independently(tmp_path):
    root = tmp_path / "data"
    make_image(root / "groundnut.jpg", (10, 20, 30))
    make_image(root / "digitalgreen.jpg", (20, 30, 40))
    make_image(root / "test.jpg", (30, 40, 50))
    manifest = tmp_path / "manifest.csv"
    first = row("groundnut.jpg", "img-1", "capture-1", "train")
    second = row("digitalgreen.jpg", "img-2", "capture-1", "val")
    second["source_id"] = "digigreen"
    third = row("test.jpg", "img-3", "capture-2", "test")
    write_manifest(manifest, [first, second, third])

    result = validate_manifest(manifest, root, REGISTRY, commercial_use=True)

    assert len(result) == 3
