import csv
from pathlib import Path

import pytest
from PIL import Image

from ml.ingest_dataset import IngestionError, build_manifest, write_manifest


def make_image(path: Path, color):
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (24, 24), color).save(path, format="JPEG")


def write_mapping(path: Path):
    path.write_text(
        "class_folder,crop,condition\n"
        "Rice_Blast,Rice,Blast\n"
        "Rice_Healthy,Rice,Healthy\n",
        encoding="utf-8",
    )


def write_groups(path: Path, rows):
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["image_path", "group_id"])
        writer.writeheader()
        writer.writerows(rows)


def test_ingests_source_split_folders_and_writes_standard_manifest(tmp_path):
    root = tmp_path / "raw"
    for split, offset in (("train", 1), ("val", 2), ("test", 3)):
        make_image(root / split / "Rice_Blast" / f"{split}.jpg", (offset, 20, 30))
    mapping = tmp_path / "classes.csv"
    write_mapping(mapping)

    rows, warnings = build_manifest(root, mapping, "plantdoc")

    assert len(rows) == 3
    assert {row["split"] for row in rows} == {"train", "val", "test"}
    assert all(row["crop"] == "Rice" for row in rows)
    assert all(row["condition"] == "Blast" for row in rows)
    assert rows[0]["source_image_id"] == rows[0]["image_path"]
    assert rows[0]["group_id"].startswith("singleton:")
    assert warnings == []

    output = tmp_path / "out" / "manifest.csv"
    write_manifest(rows, output)
    with output.open(encoding="utf-8", newline="") as handle:
        saved = list(csv.DictReader(handle))
    assert len(saved) == 3
    assert saved[0]["source_id"] == "plantdoc"


def test_requires_explicit_mapping_for_every_class_folder(tmp_path):
    root = tmp_path / "raw"
    for split in ("train", "val", "test"):
        make_image(root / split / "Unknown_Class" / f"{split}.jpg", (1, 2, 3))
    mapping = tmp_path / "classes.csv"
    write_mapping(mapping)

    with pytest.raises(IngestionError, match="No explicit class mapping"):
        build_manifest(root, mapping, "plantdoc")


def test_requires_explicit_split_generation_for_unsplit_dataset(tmp_path):
    root = tmp_path / "raw"
    for index in range(6):
        make_image(root / "Rice_Blast" / f"{index}.jpg", (index, 20, 30))
    mapping = tmp_path / "classes.csv"
    write_mapping(mapping)

    with pytest.raises(IngestionError, match="Pass --create-splits"):
        build_manifest(root, mapping, "plantdoc")


def test_seeded_split_is_reproducible_and_warns_without_group_provenance(tmp_path):
    root = tmp_path / "raw"
    for index in range(20):
        make_image(root / "Rice_Blast" / f"{index:02}.jpg", (index, 20, 30))
    mapping = tmp_path / "classes.csv"
    write_mapping(mapping)

    first, warnings = build_manifest(root, mapping, "plantdoc", create_splits=True, seed=17)
    second, _ = build_manifest(root, mapping, "plantdoc", create_splits=True, seed=17)

    assert [(r["image_path"], r["split"]) for r in first] == [
        (r["image_path"], r["split"]) for r in second
    ]
    assert {r["split"] for r in first} == {"train", "val", "test"}
    assert warnings and "image-level" in warnings[0]


def test_group_mapping_keeps_related_images_in_same_generated_split(tmp_path):
    root = tmp_path / "raw"
    for index in range(12):
        make_image(root / "Rice_Blast" / f"{index:02}.jpg", (index, 20, 30))
    mapping = tmp_path / "classes.csv"
    write_mapping(mapping)
    groups = tmp_path / "groups.csv"
    write_groups(groups, [
        {"image_path": f"Rice_Blast/{index:02}.jpg", "group_id": f"plant-{index // 2}"}
        for index in range(12)
    ])

    rows, warnings = build_manifest(
        root, mapping, "plantdoc", group_path=groups, create_splits=True, seed=3
    )

    by_group = {}
    for row in rows:
        by_group.setdefault(row["group_id"], set()).add(row["split"])
    assert all(len(splits) == 1 for splits in by_group.values())
    assert "group level" in warnings[0]


def test_rejects_group_that_crosses_official_source_splits(tmp_path):
    root = tmp_path / "raw"
    make_image(root / "train" / "Rice_Blast" / "a.jpg", (1, 2, 3))
    make_image(root / "val" / "Rice_Blast" / "c.jpg", (7, 8, 9))
    make_image(root / "test" / "Rice_Blast" / "b.jpg", (4, 5, 6))
    mapping = tmp_path / "classes.csv"
    write_mapping(mapping)
    groups = tmp_path / "groups.csv"
    write_groups(groups, [
        {"image_path": "train/Rice_Blast/a.jpg", "group_id": "same-plant"},
        {"image_path": "val/Rice_Blast/c.jpg", "group_id": "another-plant"},
        {"image_path": "test/Rice_Blast/b.jpg", "group_id": "same-plant"},
    ])

    with pytest.raises(IngestionError, match="multiple source splits"):
        build_manifest(root, mapping, "plantdoc", group_path=groups)


def test_rejects_mixed_split_and_unsplit_layout(tmp_path):
    root = tmp_path / "raw"
    make_image(root / "train" / "Rice_Blast" / "a.jpg", (1, 2, 3))
    make_image(root / "Rice_Blast" / "b.jpg", (4, 5, 6))
    mapping = tmp_path / "classes.csv"
    write_mapping(mapping)

    with pytest.raises(IngestionError, match="mixes split-folder"):
        build_manifest(root, mapping, "plantdoc")


def test_rejects_missing_group_rows_when_group_file_is_supplied(tmp_path):
    root = tmp_path / "raw"
    for split, offset in (("train", 1), ("val", 2), ("test", 3)):
        make_image(root / split / "Rice_Blast" / f"{split}.jpg", (offset, 20, 30))
    mapping = tmp_path / "classes.csv"
    write_mapping(mapping)
    groups = tmp_path / "groups.csv"
    write_groups(groups, [{"image_path": "train/Rice_Blast/train.jpg", "group_id": "plant-1"}])

    with pytest.raises(IngestionError, match="does not cover every image"):
        build_manifest(root, mapping, "plantdoc", group_path=groups)


def test_rejects_group_ids_shared_across_different_class_folders(tmp_path):
    root = tmp_path / "raw"
    for index in range(3):
        make_image(root / "Rice_Blast" / f"blast-{index}.jpg", (index, 20, 30))
        make_image(root / "Rice_Healthy" / f"healthy-{index}.jpg", (index, 30, 40))
    mapping = tmp_path / "classes.csv"
    write_mapping(mapping)
    groups = tmp_path / "groups.csv"
    write_groups(groups, [
        {"image_path": f"Rice_Blast/blast-{index}.jpg", "group_id": f"plant-{index}"}
        for index in range(3)
    ] + [
        {"image_path": f"Rice_Healthy/healthy-{index}.jpg", "group_id": f"plant-{index}"}
        for index in range(3)
    ])

    with pytest.raises(IngestionError, match="more than one class folder"):
        build_manifest(
            root, mapping, "plantdoc", group_path=groups, create_splits=True
        )
