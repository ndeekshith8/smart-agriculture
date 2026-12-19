from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from pathlib import Path


def summarize_external_predictions(
    rows: list[dict[str, str]],
    predictions: list[str],
    class_names: list[str],
) -> dict:
    if not rows:
        raise ValueError("External evaluation file contains no accepted image labels.")
    if len(rows) != len(predictions):
        raise ValueError("Prediction count must match the number of labelled images.")
    if not class_names or len(set(class_names)) != len(class_names):
        raise ValueError("Checkpoint class_names must be non-empty and unique.")
    allowed_predictions = set(class_names)
    if any(prediction not in allowed_predictions for prediction in predictions):
        raise ValueError("Every prediction must match a class in the checkpoint.")

    true_labels = [f"{row['crop']}::{row['condition']}" for row in rows]
    known_indices = [
        index for index, label in enumerate(true_labels) if label in allowed_predictions
    ]
    unknown_indices = [
        index for index, label in enumerate(true_labels) if label not in allowed_predictions
    ]
    correct_total = sum(
        true_labels[index] == predictions[index] for index in range(len(rows))
    )
    correct_known = sum(
        true_labels[index] == predictions[index] for index in known_indices
    )

    per_class = {}
    f1_values = []
    for class_name in class_names:
        support = sum(true_labels[index] == class_name for index in known_indices)
        predicted_count = sum(
            predictions[index] == class_name for index in known_indices
        )
        true_positive = sum(
            true_labels[index] == class_name and predictions[index] == class_name
            for index in known_indices
        )
        precision = true_positive / predicted_count if predicted_count else 0.0
        recall = true_positive / support if support else 0.0
        f1 = (
            2 * precision * recall / (precision + recall)
            if precision + recall else 0.0
        )
        if support:
            f1_values.append(f1)
        per_class[class_name] = {
            "support": support,
            "predicted": predicted_count,
            "precision": precision,
            "recall": recall,
            "f1": f1,
        }

    unknown_counts = Counter(true_labels[index] for index in unknown_indices)
    return {
        "evaluation_type": "independent_external_dataset",
        "images": len(rows),
        "supported_label_images": len(known_indices),
        "unsupported_label_images": len(unknown_indices),
        "supported_label_coverage": len(known_indices) / len(rows),
        "overall_accuracy": correct_total / len(rows),
        "accuracy_on_supported_labels": (
            correct_known / len(known_indices) if known_indices else None
        ),
        "macro_f1_on_supported_classes": (
            sum(f1_values) / len(f1_values) if f1_values else None
        ),
        "unsupported_true_labels": dict(sorted(unknown_counts.items())),
        "per_class": per_class,
        "note": (
            "Unsupported ground-truth labels count as incorrect in overall_accuracy. "
            "Supported-label metrics are conditional on the checkpoint label space and "
            "must be read together with supported_label_coverage. This report does not "
            "establish field readiness or calibrated confidence."
        ),
    }


def _load_rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        required = {"image_path", "crop", "condition"}
        if not reader.fieldnames or not required.issubset(reader.fieldnames):
            raise ValueError(
                "Accepted-label CSV must contain image_path,crop,condition."
            )
        rows = [
            {key: (value or "").strip() for key, value in row.items()}
            for row in reader
        ]
    if not rows:
        raise ValueError("Accepted-label CSV contains no rows.")
    return rows


def _predict(rows: list[dict[str, str]], dataset_root: Path, checkpoint_path: Path, batch_size: int) -> tuple[list[str], list[str]]:
    import torch
    from PIL import Image
    from torchvision import transforms
    from torchvision.models import mobilenet_v3_small

    if batch_size < 1:
        raise ValueError("batch_size must be positive.")
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    checkpoint = torch.load(checkpoint_path, map_location=device, weights_only=True)
    class_names = checkpoint["class_names"]
    model = mobilenet_v3_small(weights=None)
    model.classifier[-1] = torch.nn.Linear(
        model.classifier[-1].in_features, len(class_names)
    )
    model.load_state_dict(checkpoint["state_dict"])
    model.to(device).eval()

    transform = transforms.Compose([
        transforms.Resize((224, 224)),
        transforms.ToTensor(),
        transforms.Normalize(
            tuple(checkpoint.get("mean", (0.485, 0.456, 0.406))),
            tuple(checkpoint.get("std", (0.229, 0.224, 0.225))),
        ),
    ])
    root = dataset_root.resolve()
    predictions = []
    paths = []

    for start in range(0, len(rows), batch_size):
        batch_tensors = []
        batch_paths = []
        for row in rows[start:start + batch_size]:
            relative = Path(row["image_path"])
            image_path = (root / relative).resolve()
            if not image_path.is_relative_to(root) or not image_path.is_file():
                raise ValueError(f"Invalid or missing image path: {row['image_path']}")
            with Image.open(image_path) as source:
                batch_tensors.append(transform(source.convert("RGB")))
            batch_paths.append(row["image_path"])

        with torch.no_grad():
            logits = model(torch.stack(batch_tensors).to(device))
            indices = logits.argmax(dim=1).cpu().tolist()
        predictions.extend(class_names[index] for index in indices)
        paths.extend(batch_paths)

    return predictions, paths


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Evaluate a trained classifier on a separate image-level labelled dataset."
    )
    parser.add_argument("--labels", type=Path, required=True)
    parser.add_argument("--dataset-root", type=Path, required=True)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path("ml/runs/external_evaluation"))
    parser.add_argument("--batch-size", type=int, default=32)
    args = parser.parse_args()

    rows = _load_rows(args.labels)
    predictions, paths = _predict(
        rows, args.dataset_root, args.checkpoint, args.batch_size
    )
    checkpoint = __import__("torch").load(
        args.checkpoint,
        map_location="cpu",
        weights_only=True,
    )
    metrics = summarize_external_predictions(
        rows, predictions, checkpoint["class_names"]
    )

    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "external_metrics.json").write_text(
        json.dumps(metrics, indent=2), encoding="utf-8"
    )
    with (args.output / "external_predictions.csv").open(
        "w", encoding="utf-8", newline=""
    ) as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=["image_path", "true_label", "predicted_label", "is_supported_label"],
        )
        writer.writeheader()
        for row, path, prediction in zip(rows, paths, predictions):
            true_label = f"{row['crop']}::{row['condition']}"
            writer.writerow({
                "image_path": path,
                "true_label": true_label,
                "predicted_label": prediction,
                "is_supported_label": str(true_label in checkpoint["class_names"]).lower(),
            })

    print(json.dumps({
        "images": metrics["images"],
        "supported_label_coverage": metrics["supported_label_coverage"],
        "overall_accuracy": metrics["overall_accuracy"],
        "accuracy_on_supported_labels": metrics["accuracy_on_supported_labels"],
        "output": str(args.output),
    }, indent=2))


if __name__ == "__main__":
    main()
