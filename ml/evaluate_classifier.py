from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import torch
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
)
from torch.utils.data import DataLoader
from torchvision import transforms
from torchvision.models import mobilenet_v3_small

from train_classifier import CropImageDataset, MEAN, STD


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate a saved crop disease classifier.")
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--dataset-root", type=Path, required=True)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--split", choices=["val", "test"], default="test")
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--output", type=Path, default=Path("ml/runs/evaluation"))
    args = parser.parse_args()

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    checkpoint = torch.load(args.checkpoint, map_location=device, weights_only=True)
    class_names = checkpoint["class_names"]
    class_to_index = {name: index for index, name in enumerate(class_names)}

    with args.manifest.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = [row for row in csv.DictReader(handle) if row["split"] == args.split]
    if not rows:
        raise ValueError(f"No records found for split '{args.split}'.")
    for row in rows:
        if row["class_label"] not in class_to_index:
            raise ValueError(f"Unknown class in evaluation split: {row['class_label']}")

    dataset = CropImageDataset(rows, args.dataset_root.resolve(), class_to_index, training=False)
    loader = DataLoader(dataset, batch_size=args.batch_size, shuffle=False)
    model = mobilenet_v3_small(weights=None)
    model.classifier[-1] = torch.nn.Linear(
        model.classifier[-1].in_features, len(class_names)
    )
    model.load_state_dict(checkpoint["state_dict"])
    model.to(device).eval()

    actual, predicted = [], []
    with torch.no_grad():
        for images, labels in loader:
            logits = model(images.to(device))
            predicted.extend(logits.argmax(dim=1).cpu().tolist())
            actual.extend(labels.tolist())

    labels = list(range(len(class_names)))
    report = classification_report(
        actual,
        predicted,
        labels=labels,
        target_names=class_names,
        output_dict=True,
        zero_division=0,
    )
    matrix = confusion_matrix(actual, predicted, labels=labels)
    metrics = {
        "split": args.split,
        "images": len(actual),
        "accuracy": float(accuracy_score(actual, predicted)),
        "balanced_accuracy": float(balanced_accuracy_score(actual, predicted)),
        "macro_f1": float(f1_score(actual, predicted, average="macro", zero_division=0)),
        "per_class": report,
        "class_names": class_names,
        "confusion_matrix": matrix.tolist(),
        "checkpoint": str(args.checkpoint),
        "note": "This evaluation does not establish field readiness. Keep cross-dataset and out-of-distribution evaluation separate.",
    }

    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / f"{args.split}_metrics.json").write_text(
        json.dumps(metrics, indent=2), encoding="utf-8"
    )
    with (args.output / f"{args.split}_confusion_matrix.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["true_class", *class_names])
        for class_name, row in zip(class_names, matrix.tolist()):
            writer.writerow([class_name, *row])
    print(json.dumps({
        "split": args.split,
        "images": len(actual),
        "accuracy": metrics["accuracy"],
        "balanced_accuracy": metrics["balanced_accuracy"],
        "macro_f1": metrics["macro_f1"],
        "output": str(args.output),
    }, indent=2))


if __name__ == "__main__":
    main()
