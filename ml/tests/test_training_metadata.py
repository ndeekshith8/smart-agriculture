from __future__ import annotations

import hashlib

from ml.training_metadata import build_run_metadata, sha256_file


def test_sha256_file_matches_standard_digest(tmp_path):
    path = tmp_path / "manifest.csv"
    path.write_bytes(b"image_path,class_label\na.jpg,Rice::Blast\n")

    assert sha256_file(path) == hashlib.sha256(path.read_bytes()).hexdigest()


def test_run_metadata_records_manifest_config_and_split_counts(tmp_path):
    manifest = tmp_path / "manifest.csv"
    manifest.write_text("manifest fixture", encoding="utf-8")
    rows = [
        {"split": "train", "class_label": "Rice::Blast", "source_id": "rice-a", "license_id": "CC-BY-4.0"},
        {"split": "train", "class_label": "Rice::Healthy", "source_id": "rice-a", "license_id": "CC-BY-4.0"},
        {"split": "val", "class_label": "Rice::Blast", "source_id": "rice-a", "license_id": "CC-BY-4.0"},
        {"split": "test", "class_label": "Rice::Healthy", "source_id": "rice-b", "license_id": "CC0-1.0"},
    ]

    metadata = build_run_metadata(
        manifest,
        rows,
        ["Rice::Blast", "Rice::Healthy"],
        seed=17,
        epochs=12,
        batch_size=8,
        learning_rate=0.0003,
        patience=4,
        pretrained=False,
        num_workers=0,
        device="cpu",
        python_version="3.12.0",
        torch_version="2.x",
    )

    assert metadata["manifest_sha256"] == hashlib.sha256(b"manifest fixture").hexdigest()
    assert metadata["manifest_records"] == 4
    assert metadata["class_to_index"] == {"Rice::Blast": 0, "Rice::Healthy": 1}
    assert metadata["split_counts"] == {"train": 2, "val": 1, "test": 1}
    assert metadata["split_class_counts"]["train"] == {"Rice::Blast": 1, "Rice::Healthy": 1}
    assert metadata["source_ids"] == ["rice-a", "rice-b"]
    assert metadata["license_ids"] == ["CC-BY-4.0", "CC0-1.0"]
    assert metadata["training_config"]["seed"] == 17
    assert metadata["training_config"]["pretrained_weights"] is False
    assert "not guaranteed" in metadata["reproducibility_note"]
