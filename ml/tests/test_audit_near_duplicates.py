import csv
from pathlib import Path

import pytest
from PIL import Image

from ml.audit_near_duplicates import (
    DuplicateAuditError,
    average_hash,
    find_near_duplicates,
    hamming_distance,
)


def write_manifest(path: Path, rows):
    columns = ["image_path", "crop", "condition", "source_id", "split"]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def test_hash_is_stable_and_identical_images_have_zero_distance(tmp_path):
    image_path = tmp_path / "leaf.png"
    Image.new("RGB", (100, 100), (30, 160, 70)).save(image_path)
    assert average_hash(image_path) == average_hash(image_path)
    assert hamming_distance(average_hash(image_path), average_hash(image_path)) == 0


def test_finds_candidate_pair_across_splits(tmp_path):
    root = tmp_path / "images"
    root.mkdir()
    Image.new("RGB", (100, 100), (40, 150, 70)).save(root / "original.png")
    Image.new("RGB", (200, 200), (40, 150, 70)).save(root / "resized.png")
    manifest = tmp_path / "manifest.csv"
    write_manifest(manifest, [
        {"image_path": "original.png", "crop": "Rice", "condition": "Blast", "source_id": "a", "split": "train"},
        {"image_path": "resized.png", "crop": "Rice", "condition": "Blast", "source_id": "b", "split": "test"},
    ])

    pairs, report = find_near_duplicates(manifest, root)

    assert len(pairs) == 1
    assert pairs[0]["cross_split"] is True
    assert pairs[0]["same_label"] is True
    assert report["cross_split_candidate_pairs"] == 1


def test_rejects_path_traversal(tmp_path):
    root = tmp_path / "images"
    root.mkdir()
    outside = tmp_path / "outside.png"
    Image.new("RGB", (32, 32), (20, 20, 20)).save(outside)
    manifest = tmp_path / "manifest.csv"
    write_manifest(manifest, [
        {"image_path": "../outside.png", "crop": "Rice", "condition": "Blast", "source_id": "a", "split": "train"},
    ])
    with pytest.raises(DuplicateAuditError, match="escapes the dataset directory"):
        find_near_duplicates(manifest, root)


def test_rejects_invalid_threshold(tmp_path):
    root = tmp_path / "images"
    root.mkdir()
    manifest = tmp_path / "manifest.csv"
    write_manifest(manifest, [
        {"image_path": "x.png", "crop": "Rice", "condition": "Blast", "source_id": "a", "split": "train"},
    ])
    with pytest.raises(DuplicateAuditError, match="threshold"):
        find_near_duplicates(manifest, root, threshold=100)
