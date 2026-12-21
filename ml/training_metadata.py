from __future__ import annotations

import hashlib
from collections import Counter
from pathlib import Path
from typing import Any


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_run_metadata(
    manifest_path: Path,
    rows: list[dict[str, str]],
    class_names: list[str],
    *,
    seed: int,
    epochs: int,
    batch_size: int,
    learning_rate: float,
    patience: int,
    pretrained: bool,
    num_workers: int,
    device: str,
    python_version: str,
    torch_version: str,
) -> dict[str, Any]:
    split_counts = Counter(row["split"] for row in rows)
    split_class_counts: dict[str, dict[str, int]] = {}
    for split in ("train", "val", "test"):
        split_class_counts[split] = dict(sorted(
            Counter(row["class_label"] for row in rows if row["split"] == split).items()
        ))

    return {
        "manifest_sha256": sha256_file(manifest_path),
        "manifest_records": len(rows),
        "class_to_index": {name: index for index, name in enumerate(class_names)},
        "split_counts": {split: split_counts.get(split, 0) for split in ("train", "val", "test")},
        "split_class_counts": split_class_counts,
        "source_ids": sorted({row["source_id"] for row in rows}),
        "license_ids": sorted({row["license_id"] for row in rows}),
        "training_config": {
            "seed": seed,
            "epochs_requested": epochs,
            "batch_size": batch_size,
            "learning_rate": learning_rate,
            "patience": patience,
            "pretrained_weights": pretrained,
            "num_workers": num_workers,
            "optimizer": "AdamW",
            "weight_decay": 1e-4,
            "scheduler": "ReduceLROnPlateau",
            "selection_metric": "validation_macro_f1",
        },
        "runtime": {
            "device": device,
            "python_version": python_version,
            "torch_version": torch_version,
        },
        "reproducibility_note": (
            "Seeded execution is best-effort. Exact bitwise reproducibility is not "
            "guaranteed across hardware, drivers, CUDA, PyTorch or torchvision versions."
        ),
    }
