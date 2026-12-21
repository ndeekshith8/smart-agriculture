import csv
import json
from pathlib import Path

import pytest
from PIL import Image

from ml.audit_images import AuditError, audit_manifest, inspect_image


def make_image(path: Path, size=(160, 160), color=(80, 120, 160)):
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", size, color).save(path, format="PNG")


def write_manifest(path: Path, rows):
    columns = ["image_path", "crop", "condition", "source_id", "split"]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def test_inspect_image_reports_resolution_and_uniform_image_flags(tmp_path):
    image_path = tmp_path / "small.png"
    make_image(image_path, size=(64, 80), color=(20, 20, 20))

    result = inspect_image(image_path)

    assert result["width"] == 64
    assert result["height"] == 80
    assert result["review_recommended"] is True
    assert "low_resolution" in result["quality_flags"]
    assert "underexposed" in result["quality_flags"]
    assert "low_contrast" in result["quality_flags"]


def test_audit_manifest_writes_class_and_source_split_counts(tmp_path):
    root = tmp_path / "data"
    make_image(root / "rice.png")
    make_image(root / "cotton.png", color=(100, 140, 180))
    manifest = tmp_path / "manifest.csv"
    write_manifest(manifest, [
        {"image_path": "rice.png", "crop": "Rice", "condition": "Blast", "source_id": "source-a", "split": "train"},
        {"image_path": "cotton.png", "crop": "Cotton", "condition": "Healthy", "source_id": "source-b", "split": "test"},
    ])

    rows, report = audit_manifest(manifest, root)

    assert len(rows) == 2
    assert report["images_audited"] == 2
    assert report["class_split_counts"]["Rice::Blast"] == {"train": 1}
    assert report["source_split_counts"]["source-b"] == {"test": 1}
    assert "thresholds" in report


def test_audit_rejects_path_traversal(tmp_path):
    root = tmp_path / "data"
    root.mkdir()
    outside = tmp_path / "outside.png"
    make_image(outside)
    manifest = tmp_path / "manifest.csv"
    write_manifest(manifest, [
        {"image_path": "../outside.png", "crop": "Rice", "condition": "Blast", "source_id": "source-a", "split": "train"},
    ])

    with pytest.raises(AuditError, match="escapes the dataset directory"):
        audit_manifest(manifest, root)


def test_audit_rejects_missing_image(tmp_path):
    root = tmp_path / "data"
    root.mkdir()
    manifest = tmp_path / "manifest.csv"
    write_manifest(manifest, [
        {"image_path": "missing.png", "crop": "Rice", "condition": "Blast", "source_id": "source-a", "split": "train"},
    ])

    with pytest.raises(AuditError, match="does not exist"):
        audit_manifest(manifest, root)
