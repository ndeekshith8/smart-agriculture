import csv
from pathlib import Path

import pytest
from PIL import Image

from ml.prepare_digigreen_annotations import AnnotationError, prepare_annotations


def make_image(root: Path, relative: str, color=(20, 30, 40)):
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (32, 32), color).save(path, format="JPEG")
    return path


def write_annotations(path: Path, rows):
    # The source contains a free-text details column. The adapter must ignore it.
    columns = ["image_file", "crop", "diagnosis", "details", "state"]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def test_groups_multiple_expert_reviews_into_one_image_level_record(tmp_path):
    root = tmp_path / "dataset"
    make_image(root, "images/00001.jpg")
    annotations = tmp_path / "annotations.csv"
    write_annotations(annotations, [
        {
            "image_file": "images/00001.jpg",
            "crop": "Chilli",
            "diagnosis": "Leaf Curl Virus",
            "details": "Contains treatment advice that must not be exported.",
            "state": "Andhra Pradesh",
        },
        {
            "image_file": "images/00001.jpg",
            "crop": " chilli ",
            "diagnosis": " leaf curl virus ",
            "details": "Another private free-text field.",
            "state": "Andhra Pradesh",
        },
    ])

    accepted, review = prepare_annotations(annotations, root)

    assert len(accepted) == 1
    assert accepted[0]["crop"] == "Chilli"
    assert accepted[0]["condition"] == "Leaf Curl Virus"
    assert accepted[0]["annotation_count"] == "2"
    assert accepted[0]["source_id"] == "digigreen"
    assert accepted[0]["source_image_id"] == "images/00001.jpg"
    assert accepted[0]["group_id"] == "digitalgreen:images/00001.jpg"
    assert review == []
    assert "details" not in accepted[0]
    assert "state" not in accepted[0]


def test_routes_conflicting_expert_labels_to_review_queue(tmp_path):
    root = tmp_path / "dataset"
    make_image(root, "images/00002.jpg")
    annotations = tmp_path / "annotations.csv"
    write_annotations(annotations, [
        {"image_file": "images/00002.jpg", "crop": "Chilli", "diagnosis": "Thrips", "details": "x", "state": "AP"},
        {"image_file": "images/00002.jpg", "crop": "Chilli", "diagnosis": "Aphids", "details": "y", "state": "AP"},
    ])

    accepted, review = prepare_annotations(annotations, root)

    assert accepted == []
    assert len(review) == 1
    assert "conflicting_diagnosis_labels" in review[0]["review_reason"]
    assert review[0]["annotation_count"] == "2"


def test_routes_multi_diagnosis_image_to_review_instead_of_splitting_image(tmp_path):
    root = tmp_path / "dataset"
    make_image(root, "images/00003.jpg")
    annotations = tmp_path / "annotations.csv"
    write_annotations(annotations, [
        {
            "image_file": "images/00003.jpg",
            "crop": "Pigeon Pea",
            "diagnosis": "Pod Borer; Boron Deficiency",
            "details": "Do not use this free-text field.",
            "state": "Bihar",
        },
    ])

    accepted, review = prepare_annotations(annotations, root)

    assert accepted == []
    assert len(review) == 1
    assert "multiple_diagnoses_not_supported_by_single_label_baseline" in review[0]["review_reason"]


def test_rejects_path_traversal_before_reading_image(tmp_path):
    root = tmp_path / "dataset"
    root.mkdir()
    annotations = tmp_path / "annotations.csv"
    write_annotations(annotations, [
        {"image_file": "../outside.jpg", "crop": "Rice", "diagnosis": "Blast", "details": "", "state": ""},
    ])

    with pytest.raises(AnnotationError, match="Unsafe image_file path"):
        prepare_annotations(annotations, root)


def test_rejects_missing_or_corrupt_image(tmp_path):
    root = tmp_path / "dataset"
    root.mkdir()
    annotations = tmp_path / "annotations.csv"
    write_annotations(annotations, [
        {"image_file": "images/missing.jpg", "crop": "Rice", "diagnosis": "Blast", "details": "", "state": ""},
    ])

    with pytest.raises(AnnotationError, match="does not exist"):
        prepare_annotations(annotations, root)


def test_rejects_annotation_file_without_required_columns(tmp_path):
    root = tmp_path / "dataset"
    root.mkdir()
    annotations = tmp_path / "annotations.csv"
    annotations.write_text("image_file,crop\nimages/a.jpg,Rice\n", encoding="utf-8")

    with pytest.raises(AnnotationError, match="must contain"):
        prepare_annotations(annotations, root)



def test_flags_rare_classes_without_discarding_valid_field_images(tmp_path):
    root = tmp_path / "dataset"
    rows = []
    for index in range(1, 4):
        relative = f"images/chilli_{index}.jpg"
        make_image(root, relative, color=(index * 20, 30, 40))
        rows.append({
            "image_file": relative,
            "crop": "Chilli",
            "diagnosis": "Leaf Curl Virus",
            "details": "",
            "state": "Andhra Pradesh",
        })
    rare_relative = "images/rice_1.jpg"
    make_image(root, rare_relative, color=(80, 90, 100))
    rows.append({
        "image_file": rare_relative,
        "crop": "Rice",
        "diagnosis": "Blast",
        "details": "",
        "state": "Andhra Pradesh",
    })
    annotations = tmp_path / "annotations.csv"
    write_annotations(annotations, rows)

    accepted, review = prepare_annotations(annotations, root)

    assert len(accepted) == 4
    assert review == []
    chilli = [row for row in accepted if row["crop"] == "Chilli"]
    rice = [row for row in accepted if row["crop"] == "Rice"]
    assert {row["unique_image_class_support"] for row in chilli} == {"3"}
    assert {row["sample_support_flag"] for row in chilli} == {
        "low_sample_count_review_metrics_cautiously"
    }
    assert rice[0]["unique_image_class_support"] == "1"
    assert rice[0]["sample_support_flag"] == "too_few_images_for_three_way_split"
