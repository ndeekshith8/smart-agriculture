from __future__ import annotations

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from PIL import Image, ImageStat, UnidentifiedImageError


class AuditError(ValueError):
    """Raised when an image-quality audit cannot be completed safely."""


def _laplacian_variance(gray: np.ndarray) -> float:
    """Return a simple sharpness proxy; lower values can indicate blur."""
    if gray.shape[0] < 3 or gray.shape[1] < 3:
        return 0.0
    center = gray[1:-1, 1:-1]
    laplacian = (
        gray[:-2, 1:-1]
        + gray[2:, 1:-1]
        + gray[1:-1, :-2]
        + gray[1:-1, 2:]
        - (4.0 * center)
    )
    return float(np.var(laplacian))


def inspect_image(
    image_path: Path,
    *,
    min_width: int = 128,
    min_height: int = 128,
    blur_threshold: float = 35.0,
    dark_threshold: float = 35.0,
    bright_threshold: float = 220.0,
    contrast_threshold: float = 18.0,
) -> dict[str, object]:
    try:
        with Image.open(image_path) as opened:
            image = opened.convert("RGB")
            width, height = image.size
            gray_image = image.convert("L")
            gray = np.asarray(gray_image, dtype=np.float32)
            brightness = float(np.mean(gray))
            contrast = float(np.std(gray))
            sharpness = _laplacian_variance(gray)
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise AuditError(f"Image cannot be decoded: {image_path}") from exc

    flags: list[str] = []
    if width < min_width or height < min_height:
        flags.append("low_resolution")
    if sharpness < blur_threshold:
        flags.append("possible_blur")
    if brightness < dark_threshold:
        flags.append("underexposed")
    elif brightness > bright_threshold:
        flags.append("overexposed")
    if contrast < contrast_threshold:
        flags.append("low_contrast")

    return {
        "width": width,
        "height": height,
        "brightness_mean": round(brightness, 2),
        "contrast_std": round(contrast, 2),
        "sharpness_variance": round(sharpness, 2),
        "quality_flags": ";".join(flags),
        "review_recommended": bool(flags),
    }


def audit_manifest(
    manifest_path: Path,
    dataset_root: Path,
    *,
    min_width: int = 128,
    min_height: int = 128,
    blur_threshold: float = 35.0,
    dark_threshold: float = 35.0,
    bright_threshold: float = 220.0,
    contrast_threshold: float = 18.0,
) -> tuple[list[dict[str, str]], dict[str, object]]:
    dataset_root = dataset_root.resolve()
    with manifest_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        required = {"image_path", "crop", "condition", "source_id", "split"}
        if not reader.fieldnames or not required.issubset(reader.fieldnames):
            missing = sorted(required - set(reader.fieldnames or []))
            raise AuditError(f"Manifest is missing required columns: {', '.join(missing)}")
        source_rows = list(reader)

    if not source_rows:
        raise AuditError("Manifest contains no image records.")

    audited: list[dict[str, str]] = []
    flag_counts: Counter[str] = Counter()
    by_class: dict[str, Counter[str]] = defaultdict(Counter)
    by_source: dict[str, Counter[str]] = defaultdict(Counter)

    for line_number, row in enumerate(source_rows, start=2):
        relative_path = (row.get("image_path") or "").strip()
        if not relative_path:
            raise AuditError(f"Line {line_number}: image_path cannot be empty.")
        image_path = (dataset_root / relative_path).resolve()
        if not image_path.is_relative_to(dataset_root):
            raise AuditError(f"Line {line_number}: image path escapes the dataset directory.")
        if not image_path.is_file():
            raise AuditError(f"Line {line_number}: image file does not exist: {relative_path}")

        metrics = inspect_image(
            image_path,
            min_width=min_width,
            min_height=min_height,
            blur_threshold=blur_threshold,
            dark_threshold=dark_threshold,
            bright_threshold=bright_threshold,
            contrast_threshold=contrast_threshold,
        )
        flags = [item for item in str(metrics["quality_flags"]).split(";") if item]
        for flag in flags:
            flag_counts[flag] += 1

        class_label = f"{(row.get('crop') or '').strip()}::{(row.get('condition') or '').strip()}"
        source_id = (row.get("source_id") or "").strip()
        split = (row.get("split") or "").strip()
        by_class[class_label][split] += 1
        by_source[source_id][split] += 1
        audited.append({**row, **{key: str(value) for key, value in metrics.items()}})

    review_count = sum(row["review_recommended"] == "True" for row in audited)
    report: dict[str, object] = {
        "images_audited": len(audited),
        "images_recommended_for_review": review_count,
        "review_percentage": round(review_count * 100 / len(audited), 2),
        "flag_counts": dict(sorted(flag_counts.items())),
        "class_split_counts": {key: dict(sorted(value.items())) for key, value in sorted(by_class.items())},
        "source_split_counts": {key: dict(sorted(value.items())) for key, value in sorted(by_source.items())},
        "thresholds": {
            "min_width": min_width,
            "min_height": min_height,
            "blur_threshold": blur_threshold,
            "dark_threshold": dark_threshold,
            "bright_threshold": bright_threshold,
            "contrast_threshold": contrast_threshold,
        },
        "interpretation": (
            "Flags are screening hints, not automatic rejection or a diagnosis. "
            "Review flagged images and a sample of unflagged images manually."
        ),
    }
    return audited, report


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Screen crop-disease images for quality issues and dataset imbalance."
    )
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--dataset-root", type=Path, required=True)
    parser.add_argument("--output-csv", type=Path, required=True)
    parser.add_argument("--output-report", type=Path, required=True)
    parser.add_argument("--min-width", type=int, default=128)
    parser.add_argument("--min-height", type=int, default=128)
    parser.add_argument("--blur-threshold", type=float, default=35.0)
    parser.add_argument("--dark-threshold", type=float, default=35.0)
    parser.add_argument("--bright-threshold", type=float, default=220.0)
    parser.add_argument("--contrast-threshold", type=float, default=18.0)
    args = parser.parse_args()

    if min(args.min_width, args.min_height) < 1:
        parser.error("minimum image dimensions must be positive")

    rows, report = audit_manifest(
        args.manifest,
        args.dataset_root,
        min_width=args.min_width,
        min_height=args.min_height,
        blur_threshold=args.blur_threshold,
        dark_threshold=args.dark_threshold,
        bright_threshold=args.bright_threshold,
        contrast_threshold=args.contrast_threshold,
    )
    args.output_csv.parent.mkdir(parents=True, exist_ok=True)
    with args.output_csv.open("w", encoding="utf-8", newline="") as handle:
        columns = list(rows[0].keys())
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)
    args.output_report.parent.mkdir(parents=True, exist_ok=True)
    args.output_report.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(
        f"Audited {report['images_audited']} images; "
        f"{report['images_recommended_for_review']} recommended for manual review."
    )
    print(f"Image audit CSV: {args.output_csv}")
    print(f"Dataset summary: {args.output_report}")


if __name__ == "__main__":
    main()
