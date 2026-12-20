from __future__ import annotations

import argparse
import csv
import hashlib
from pathlib import Path
from typing import Iterable

from PIL import Image, UnidentifiedImageError


REQUIRED_COLUMNS = {
    "image_path",
    "crop",
    "condition",
    "source_id",
    "source_image_id",
    "group_id",
    "split",
}
VALID_SPLITS = {"train", "val", "test"}
OUTPUT_COLUMNS = [
    "image_path",
    "crop",
    "condition",
    "class_label",
    "source_id",
    "source_image_id",
    "group_id",
    "split",
    "sha256",
    "license_id",
    "commercial_use_status",
    "source_url",
    "attribution",
]


class ManifestError(ValueError):
    pass


def read_source_registry(path: Path) -> dict[str, dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = csv.DictReader(handle)
        if not rows.fieldnames or "source_id" not in rows.fieldnames:
            raise ManifestError("Dataset source registry must contain a source_id column.")
        registry = {}
        for row in rows:
            source_id = (row.get("source_id") or "").strip()
            if not source_id:
                raise ManifestError("Dataset source registry contains an empty source_id.")
            registry[source_id] = row
    return registry


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate_manifest(
    manifest_path: Path,
    dataset_root: Path,
    registry_path: Path,
    commercial_use: bool = False,
) -> list[dict[str, str]]:
    dataset_root = dataset_root.resolve()
    registry = read_source_registry(registry_path)

    with manifest_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise ManifestError("Manifest is empty.")
        missing = REQUIRED_COLUMNS - set(reader.fieldnames)
        if missing:
            raise ManifestError(f"Manifest is missing columns: {', '.join(sorted(missing))}")
        source_rows = list(reader)

    if not source_rows:
        raise ManifestError("Manifest contains no image records.")

    seen_source_ids: set[tuple[str, str]] = set()
    seen_hashes: dict[str, str] = {}
    group_splits: dict[tuple[str, str], str] = {}
    cleaned: list[dict[str, str]] = []

    for line_number, row in enumerate(source_rows, start=2):
        values = {key: (row.get(key) or "").strip() for key in REQUIRED_COLUMNS}
        for key in REQUIRED_COLUMNS:
            if not values[key]:
                raise ManifestError(f"Line {line_number}: '{key}' cannot be empty.")

        if values["split"] not in VALID_SPLITS:
            raise ManifestError(
                f"Line {line_number}: split must be one of {', '.join(sorted(VALID_SPLITS))}."
            )

        source = registry.get(values["source_id"])
        if source is None:
            raise ManifestError(
                f"Line {line_number}: unknown source_id '{values['source_id']}'."
            )

        commercial_status = (source.get("commercial_use_status") or "").strip()
        if commercial_use and commercial_status != "allowed_with_attribution":
            raise ManifestError(
                f"Line {line_number}: dataset '{values['source_id']}' is not cleared for "
                "commercial training. Review its licence or obtain written permission."
            )

        image_path = (dataset_root / values["image_path"]).resolve()
        if not image_path.is_relative_to(dataset_root):
            raise ManifestError(f"Line {line_number}: image path escapes the dataset directory.")
        if not image_path.is_file():
            raise ManifestError(f"Line {line_number}: image file does not exist: {values['image_path']}")

        try:
            with Image.open(image_path) as image:
                image.verify()
        except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
            raise ManifestError(f"Line {line_number}: image cannot be decoded: {values['image_path']}") from exc

        source_key = (values["source_id"], values["source_image_id"])
        if source_key in seen_source_ids:
            raise ManifestError(f"Line {line_number}: duplicate source image identifier {source_key}.")
        seen_source_ids.add(source_key)

        file_hash = sha256_file(image_path)
        if file_hash in seen_hashes:
            raise ManifestError(
                f"Line {line_number}: exact duplicate image found in rows "
                f"{seen_hashes[file_hash]} and {line_number}."
            )
        seen_hashes[file_hash] = str(line_number)

        group_id = values["group_id"]
        group_key = (values["source_id"], group_id)
        previous_split = group_splits.setdefault(group_key, values["split"])
        if previous_split != values["split"]:
            raise ManifestError(
                f"Line {line_number}: group '{group_id}' from source "
                f"'{values['source_id']}' appears in both '{previous_split}' "
                f"and '{values['split']}' splits."
            )

        cleaned.append({
            **values,
            "class_label": f"{values['crop']}::{values['condition']}",
            "sha256": file_hash,
            "license_id": source.get("license_id", ""),
            "commercial_use_status": commercial_status,
            "source_url": source.get("source_url", ""),
            "attribution": source.get("attribution", ""),
        })

    splits = {row["split"] for row in cleaned}
    if not {"train", "val", "test"}.issubset(splits):
        raise ManifestError("Manifest must contain train, val and test splits.")

    return cleaned


def write_manifest(rows: Iterable[dict[str, str]], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=OUTPUT_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate and normalize a crop disease image manifest.")
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--dataset-root", type=Path, required=True)
    parser.add_argument("--registry", type=Path, default=Path(__file__).with_name("dataset_sources.csv"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--commercial-use", action="store_true")
    args = parser.parse_args()

    rows = validate_manifest(
        manifest_path=args.manifest,
        dataset_root=args.dataset_root,
        registry_path=args.registry,
        commercial_use=args.commercial_use,
    )
    write_manifest(rows, args.output)
    counts = {split: sum(row["split"] == split for row in rows) for split in sorted(VALID_SPLITS)}
    print(f"Validated {len(rows)} images. Split counts: {counts}")
    print(f"Clean manifest written to: {args.output}")


if __name__ == "__main__":
    main()
