from __future__ import annotations

import argparse
import csv
import random
from collections import defaultdict
from pathlib import Path, PurePosixPath

SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
SPLITS = ("train", "val", "test")
MANIFEST_COLUMNS = [
    "image_path", "crop", "condition", "source_id",
    "source_image_id", "group_id", "split",
]


class IngestionError(ValueError):
    """Raised when a dataset cannot be converted safely."""


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise IngestionError(f"{path} has no CSV header.")
        return [
            {key: (value or "").strip() for key, value in row.items() if key}
            for row in reader
        ]


def load_class_mapping(path: Path) -> dict[str, tuple[str, str]]:
    rows = _read_csv(path)
    required = {"class_folder", "crop", "condition"}
    if not rows or not required.issubset(rows[0]):
        raise IngestionError(
            "Class mapping must contain class_folder,crop,condition and at least one row."
        )

    mapping: dict[str, tuple[str, str]] = {}
    for line, row in enumerate(rows, start=2):
        folder = row.get("class_folder", "").strip()
        crop = row.get("crop", "").strip()
        condition = row.get("condition", "").strip()
        if not folder or not crop or not condition:
            raise IngestionError(f"Class mapping line {line} contains an empty value.")
        if "/" in folder or "\\" in folder or folder in {".", ".."}:
            raise IngestionError(f"Class folder must be a single directory name (line {line}).")
        if folder in mapping:
            raise IngestionError(f"Duplicate class_folder mapping: {folder}")
        mapping[folder] = (crop, condition)
    return mapping


def load_group_mapping(path: Path | None) -> dict[str, str]:
    if path is None:
        return {}
    rows = _read_csv(path)
    required = {"image_path", "group_id"}
    if not rows or not required.issubset(rows[0]):
        raise IngestionError("Group mapping must contain image_path,group_id.")
    result: dict[str, str] = {}
    for line, row in enumerate(rows, start=2):
        image_path = row.get("image_path", "").strip().replace("\\", "/")
        group_id = row.get("group_id", "").strip()
        relative = PurePosixPath(image_path)
        if not image_path or relative.is_absolute() or ".." in relative.parts or not group_id:
            raise IngestionError(f"Invalid image_path or group_id in group mapping line {line}.")
        if image_path in result:
            raise IngestionError(f"Duplicate image_path in group mapping: {image_path}")
        result[image_path] = group_id
    return result


def _image_records(root: Path, mapping: dict[str, tuple[str, str]]) -> tuple[list[dict], bool]:
    root = root.resolve()
    files = sorted(
        path for path in root.rglob("*")
        if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS
    )
    if not files:
        raise IngestionError(f"No supported images found under {root}.")

    split_flags = []
    for path in files:
        resolved = path.resolve()
        if not resolved.is_relative_to(root):
            raise IngestionError(f"Image path resolves outside dataset root: {path}")
        parts = path.relative_to(root).parts
        split_flags.append(bool(parts and parts[0].lower() in SPLITS))

    if any(split_flags) and not all(split_flags):
        raise IngestionError(
            "Dataset mixes split-folder and unsplit layouts. Separate the layouts before ingestion."
        )
    has_splits = all(split_flags)

    records = []
    seen_relative: set[str] = set()
    for path in files:
        relative = path.relative_to(root).as_posix()
        if relative in seen_relative:
            raise IngestionError(f"Duplicate image path: {relative}")
        seen_relative.add(relative)
        parts = Path(relative).parts
        if has_splits:
            split = parts[0].lower()
            if len(parts) < 3:
                raise IngestionError(f"Expected split/class/image layout, found: {relative}")
            class_folder = parts[1]
        else:
            split = ""
            if len(parts) < 2:
                raise IngestionError(f"Expected class/image layout, found: {relative}")
            class_folder = parts[0]

        if class_folder not in mapping:
            raise IngestionError(
                f"No explicit class mapping for folder '{class_folder}' (image: {relative})."
            )
        crop, condition = mapping[class_folder]
        records.append({
            "image_path": relative,
            "crop": crop,
            "condition": condition,
            "class_folder": class_folder,
            "split": split,
        })
    return records, has_splits


def _split_counts(total: int) -> tuple[int, int, int]:
    if total < 3:
        raise IngestionError(
            "Each class needs at least three independent images/groups to create train, val and test splits."
        )
    train = max(1, int(total * 0.70))
    val = max(1, int(total * 0.15))
    test = total - train - val
    if test < 1:
        test = 1
        if train > val:
            train -= 1
        else:
            val -= 1
    return train, val, test


def assign_stratified_splits(
    records: list[dict], seed: int, group_mapping: dict[str, str]
) -> None:
    buckets: dict[str, dict[str, list[dict]]] = defaultdict(lambda: defaultdict(list))
    for record in records:
        group_id = group_mapping.get(record["image_path"], f"singleton:{record['image_path']}")
        record["group_id"] = group_id
        buckets[record["class_folder"]][group_id].append(record)

    group_classes: dict[str, set[str]] = defaultdict(set)
    for class_folder, groups in buckets.items():
        for group_id in groups:
            group_classes[group_id].add(class_folder)
    cross_class_groups = [group for group, classes in group_classes.items() if len(classes) > 1]
    if cross_class_groups:
        raise IngestionError(
            "A group_id maps to more than one class folder; resolve the labels or "
            "use a source-specific grouping strategy. First group: "
            + sorted(cross_class_groups)[0]
        )

    for class_folder, groups in buckets.items():
        if group_mapping:
            missing = [
                record["image_path"] for record in records
                if record["class_folder"] == class_folder
                and record["image_path"] not in group_mapping
            ]
            if missing:
                raise IngestionError(
                    "A group mapping file was supplied but does not cover every image; "
                    f"first missing path: {missing[0]}"
                )
        counts = _split_counts(len(groups))
        group_ids = sorted(groups)
        random.Random(f"{seed}:{class_folder}").shuffle(group_ids)
        boundaries = (counts[0], counts[0] + counts[1])
        for index, group_id in enumerate(group_ids):
            split = "train" if index < boundaries[0] else (
                "val" if index < boundaries[1] else "test"
            )
            for record in groups[group_id]:
                record["split"] = split


def build_manifest(
    dataset_root: Path,
    mapping_path: Path,
    source_id: str,
    group_path: Path | None = None,
    create_splits: bool = False,
    seed: int = 42,
) -> tuple[list[dict[str, str]], list[str]]:
    if not source_id.strip():
        raise IngestionError("source_id cannot be empty.")
    mapping = load_class_mapping(mapping_path)
    group_mapping = load_group_mapping(group_path)
    records, has_splits = _image_records(dataset_root, mapping)
    warnings: list[str] = []

    if has_splits and create_splits:
        raise IngestionError(
            "The dataset already has split folders; do not also request generated splits."
        )
    if not has_splits and not create_splits:
        raise IngestionError(
            "No train/val/test folders found. Pass --create-splits to create a seeded "
            "stratified split, or organize the source's official splits first."
        )

    if has_splits:
        found_splits = {record["split"] for record in records}
        if not set(SPLITS).issubset(found_splits):
            raise IngestionError(
                "Source split folders must include train, val and test; "
                f"found: {', '.join(sorted(found_splits))}."
            )
        for record in records:
            record["group_id"] = group_mapping.get(
                record["image_path"], f"singleton:{record['image_path']}"
            )
        if group_mapping:
            missing = [
                record["image_path"] for record in records
                if record["image_path"] not in group_mapping
            ]
            if missing:
                raise IngestionError(
                    "A group mapping file was supplied but does not cover every image; "
                    f"first missing path: {missing[0]}"
                )
        # A supplied group must never cross source-provided splits.
        group_splits: dict[str, str] = {}
        for record in records:
            previous = group_splits.setdefault(record["group_id"], record["split"])
            if previous != record["split"]:
                raise IngestionError(
                    f"Group '{record['group_id']}' appears in multiple source splits."
                )
    else:
        assign_stratified_splits(records, seed, group_mapping)
        if not group_mapping:
            warnings.append(
                "No plant/capture group IDs were supplied. Singleton groups were created "
                "per image; the split is image-level and may contain related photos across splits."
            )
        else:
            warnings.append(
                "Splits were generated by class at group level using the supplied group IDs; "
                "review class balance and group provenance before training."
            )

    manifest = []
    for record in records:
        manifest.append({
            "image_path": record["image_path"],
            "crop": record["crop"],
            "condition": record["condition"],
            "source_id": source_id.strip(),
            "source_image_id": record["image_path"],
            "group_id": record["group_id"],
            "split": record["split"],
        })
    manifest.sort(key=lambda row: row["image_path"])
    return manifest, warnings


def write_manifest(rows: list[dict[str, str]], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=MANIFEST_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Convert an explicitly mapped crop dataset folder into a manifest."
    )
    parser.add_argument("--dataset-root", type=Path, required=True)
    parser.add_argument("--class-mapping", type=Path, required=True)
    parser.add_argument("--source-id", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--groups", type=Path)
    parser.add_argument("--create-splits", action="store_true")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    rows, warnings = build_manifest(
        dataset_root=args.dataset_root,
        mapping_path=args.class_mapping,
        source_id=args.source_id,
        group_path=args.groups,
        create_splits=args.create_splits,
        seed=args.seed,
    )
    write_manifest(rows, args.output)
    counts = {split: sum(row["split"] == split for row in rows) for split in SPLITS}
    print(f"Discovered {len(rows)} images across {len({r['crop'] + '::' + r['condition'] for r in rows})} mapped classes.")
    print(f"Split counts: {counts}")
    for warning in warnings:
        print(f"WARNING: {warning}")
    print(f"Manifest written to: {args.output}")


if __name__ == "__main__":
    main()
