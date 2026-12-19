from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from PIL import Image, UnidentifiedImageError


class DuplicateAuditError(ValueError):
    """Raised when duplicate screening cannot safely read the manifest or images."""


def average_hash(image_path: Path, hash_size: int = 8) -> int:
    """Create a compact average perceptual hash using Pillow only."""
    if hash_size < 2:
        raise ValueError("hash_size must be at least 2")
    try:
        with Image.open(image_path) as opened:
            pixels = list(
                opened.convert("L").resize((hash_size, hash_size), Image.Resampling.LANCZOS).getdata()
            )
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise DuplicateAuditError(f"Image cannot be decoded: {image_path}") from exc
    average = sum(pixels) / len(pixels)
    result = 0
    for pixel in pixels:
        result = (result << 1) | int(pixel >= average)
    return result


def hamming_distance(left: int, right: int) -> int:
    return (left ^ right).bit_count()


def find_near_duplicates(
    manifest_path: Path,
    dataset_root: Path,
    *,
    threshold: int = 5,
    hash_size: int = 8,
) -> tuple[list[dict[str, object]], dict[str, object]]:
    if threshold < 0 or threshold > hash_size * hash_size:
        raise DuplicateAuditError("threshold must be between 0 and hash_size squared")
    root = dataset_root.resolve()
    with manifest_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        required = {"image_path", "crop", "condition", "source_id", "split"}
        if not reader.fieldnames or not required.issubset(reader.fieldnames):
            missing = sorted(required - set(reader.fieldnames or []))
            raise DuplicateAuditError(f"Manifest is missing required columns: {', '.join(missing)}")
        rows = list(reader)
    if not rows:
        raise DuplicateAuditError("Manifest contains no image records.")

    records: list[dict[str, object]] = []
    seen_paths: set[str] = set()
    for line_number, row in enumerate(rows, start=2):
        relative = (row.get("image_path") or "").strip()
        if not relative:
            raise DuplicateAuditError(f"Line {line_number}: image_path cannot be empty.")
        path = (root / relative).resolve()
        if not path.is_relative_to(root):
            raise DuplicateAuditError(f"Line {line_number}: image path escapes the dataset directory.")
        if not path.is_file():
            raise DuplicateAuditError(f"Line {line_number}: image file does not exist: {relative}")
        canonical = str(path)
        if canonical in seen_paths:
            raise DuplicateAuditError(f"Line {line_number}: repeated manifest path: {relative}")
        seen_paths.add(canonical)
        records.append({
            "image_path": relative,
            "crop": (row.get("crop") or "").strip(),
            "condition": (row.get("condition") or "").strip(),
            "source_id": (row.get("source_id") or "").strip(),
            "split": (row.get("split") or "").strip(),
            "hash": average_hash(path, hash_size),
        })

    pairs: list[dict[str, object]] = []
    for index, first in enumerate(records):
        for second in records[index + 1:]:
            distance = hamming_distance(int(first["hash"]), int(second["hash"]))
            if distance <= threshold:
                pairs.append({
                    "image_path_a": first["image_path"],
                    "image_path_b": second["image_path"],
                    "hamming_distance": distance,
                    "split_a": first["split"],
                    "split_b": second["split"],
                    "cross_split": first["split"] != second["split"],
                    "same_label": (
                        first["crop"] == second["crop"]
                        and first["condition"] == second["condition"]
                    ),
                    "source_a": first["source_id"],
                    "source_b": second["source_id"],
                })

    cross_split = sum(bool(pair["cross_split"]) for pair in pairs)
    report = {
        "images_screened": len(records),
        "candidate_pairs": len(pairs),
        "cross_split_candidate_pairs": cross_split,
        "threshold": threshold,
        "hash_size": hash_size,
        "method": "average_hash",
        "interpretation": (
            "These are candidate visual similarities, not confirmed duplicates. "
            "Review pairs manually; do not delete automatically. Investigate every "
            "cross-split pair before training to prevent leakage."
        ),
    }
    return pairs, report


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Find visually similar crop images that may cause train/test leakage."
    )
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--dataset-root", type=Path, required=True)
    parser.add_argument("--output-csv", type=Path, required=True)
    parser.add_argument("--output-report", type=Path, required=True)
    parser.add_argument("--threshold", type=int, default=5)
    parser.add_argument("--hash-size", type=int, default=8)
    args = parser.parse_args()
    try:
        pairs, report = find_near_duplicates(
            args.manifest, args.dataset_root,
            threshold=args.threshold, hash_size=args.hash_size,
        )
    except DuplicateAuditError as exc:
        parser.error(str(exc))
    args.output_csv.parent.mkdir(parents=True, exist_ok=True)
    with args.output_csv.open("w", encoding="utf-8", newline="") as handle:
        columns = [
            "image_path_a", "image_path_b", "hamming_distance", "split_a",
            "split_b", "cross_split", "same_label", "source_a", "source_b",
        ]
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(pairs)
    args.output_report.parent.mkdir(parents=True, exist_ok=True)
    args.output_report.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(
        f"Screened {report['images_screened']} images; found "
        f"{report['candidate_pairs']} candidate pairs, including "
        f"{report['cross_split_candidate_pairs']} cross-split pairs."
    )
    print(f"Candidate pairs: {args.output_csv}")
    print(f"Summary: {args.output_report}")


if __name__ == "__main__":
    main()
