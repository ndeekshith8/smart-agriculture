from __future__ import annotations

import argparse
import csv
from collections import defaultdict
from pathlib import Path, PurePosixPath

from PIL import Image, UnidentifiedImageError


SOURCE_ID = "digigreen"
ACCEPTED_COLUMNS = [
    "image_path", "crop", "condition", "source_id",
    "source_image_id", "group_id", "annotation_count",
    "unique_image_class_support", "sample_support_flag",
]
REVIEW_COLUMNS = [
    "image_path", "annotation_count", "review_reason",
    "observed_crops", "observed_diagnoses",
]


class AnnotationError(ValueError):
    """Raised when source annotations cannot be processed safely."""


def _normalise_label(value: str) -> str:
    return " ".join(value.strip().casefold().split())


def _safe_image_path(value: str) -> str:
    raw = value.strip().replace("\\", "/")
    path = PurePosixPath(raw)
    if not raw or path.is_absolute() or ".." in path.parts:
        raise AnnotationError(f"Unsafe image_file path: {value!r}")
    if not path.parts or path.suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp"}:
        raise AnnotationError(f"Unsupported image_file path: {value!r}")
    return path.as_posix()


def _read_annotations(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        required = {"image_file", "crop", "diagnosis"}
        if not reader.fieldnames or not required.issubset(reader.fieldnames):
            raise AnnotationError(
                "Annotation CSV must contain image_file,crop,diagnosis columns."
            )
        rows = []
        for line_number, row in enumerate(reader, start=2):
            image_path = _safe_image_path(row.get("image_file") or "")
            crop = (row.get("crop") or "").strip()
            diagnosis = (row.get("diagnosis") or "").strip()
            if not crop or not diagnosis:
                raise AnnotationError(
                    f"Annotation CSV line {line_number} has an empty crop or diagnosis."
                )
            # Intentionally do not read or export the source 'details' field.
            rows.append({
                "image_path": image_path,
                "crop": crop,
                "diagnosis": diagnosis,
            })
    if not rows:
        raise AnnotationError("Annotation CSV contains no records.")
    return rows


def _diagnosis_parts(value: str) -> tuple[str, ...]:
    parts = tuple(
        sorted({_normalise_label(part) for part in value.split(";") if part.strip()})
    )
    if not parts:
        raise AnnotationError("An annotation contains an empty diagnosis.")
    return parts


def _verify_image(dataset_root: Path, relative_path: str) -> None:
    root = dataset_root.resolve()
    path = (root / relative_path).resolve()
    if not path.is_relative_to(root):
        raise AnnotationError(f"Image path escapes dataset root: {relative_path}")
    if not path.is_file():
        raise AnnotationError(f"Image file does not exist: {relative_path}")
    try:
        with Image.open(path) as image:
            image.verify()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise AnnotationError(f"Image cannot be decoded: {relative_path}") from exc


def prepare_annotations(
    annotations_path: Path, dataset_root: Path
) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    rows = _read_annotations(annotations_path)
    grouped: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in rows:
        grouped[row["image_path"]].append(row)

    accepted: list[dict[str, str]] = []
    review: list[dict[str, str]] = []

    for image_path in sorted(grouped):
        image_rows = grouped[image_path]
        _verify_image(dataset_root, image_path)

        crops: dict[str, str] = {}
        for row in image_rows:
            crops.setdefault(_normalise_label(row["crop"]), row["crop"])
        diagnoses = {_diagnosis_parts(row["diagnosis"]) for row in image_rows}
        reasons = []
        if len(crops) != 1:
            reasons.append("conflicting_crop_labels")
        if len(diagnoses) != 1:
            reasons.append("conflicting_diagnosis_labels")

        single_diagnosis = next(iter(diagnoses)) if len(diagnoses) == 1 else ()
        if len(single_diagnosis) > 1:
            reasons.append("multiple_diagnoses_not_supported_by_single_label_baseline")

        if reasons:
            review.append({
                "image_path": image_path,
                "annotation_count": str(len(image_rows)),
                "review_reason": ";".join(reasons),
                "observed_crops": " | ".join(sorted(crops.values())),
                "observed_diagnoses": " | ".join(
                    sorted({row["diagnosis"] for row in image_rows})
                ),
            })
            continue

        crop = next(iter(crops.values()))
        condition = next(
            row["diagnosis"] for row in image_rows
            if _diagnosis_parts(row["diagnosis"]) == single_diagnosis
        )
        accepted.append({
            "image_path": image_path,
            "crop": crop,
            "condition": condition,
            "source_id": SOURCE_ID,
            "source_image_id": image_path,
            "group_id": f"digitalgreen:{image_path}",
            "annotation_count": str(len(image_rows)),
        })

    # Keep rare but valid field images for external coverage reporting. Flag
    # low-support labels rather than discarding them or pretending they support
    # a reliable train/validation/test split.
    class_support: dict[str, int] = defaultdict(int)
    for record in accepted:
        label_key = (
            _normalise_label(record["crop"]),
            _normalise_label(record["condition"]),
        )
        class_support[label_key] += 1

    for record in accepted:
        label_key = (
            _normalise_label(record["crop"]),
            _normalise_label(record["condition"]),
        )
        support = class_support[label_key]
        record["unique_image_class_support"] = str(support)
        if support < 3:
            record["sample_support_flag"] = "too_few_images_for_three_way_split"
        elif support < 10:
            record["sample_support_flag"] = "low_sample_count_review_metrics_cautiously"
        else:
            record["sample_support_flag"] = "support_at_least_10_images"

    return accepted, review


def _write_csv(path: Path, rows: list[dict[str, str]], columns: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Group Digital Green expert reviews into image-level labels."
    )
    parser.add_argument("--annotations", type=Path, required=True)
    parser.add_argument("--dataset-root", type=Path, required=True)
    parser.add_argument("--accepted-output", type=Path, required=True)
    parser.add_argument("--review-output", type=Path, required=True)
    args = parser.parse_args()

    accepted, review = prepare_annotations(args.annotations, args.dataset_root)
    _write_csv(args.accepted_output, accepted, ACCEPTED_COLUMNS)
    _write_csv(args.review_output, review, REVIEW_COLUMNS)

    print(
        f"Processed {len(accepted) + len(review)} unique images: "
        f"{len(accepted)} accepted, {len(review)} require review."
    )
    print(f"Accepted labels: {args.accepted_output}")
    print(f"Review queue: {args.review_output}")
    print("Source details/free-text advice were not imported.")


if __name__ == "__main__":
    main()
