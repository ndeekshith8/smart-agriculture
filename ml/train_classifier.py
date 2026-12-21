from __future__ import annotations

import argparse
import csv
import json
import platform
import random
from collections import Counter
from pathlib import Path

import numpy as np
import torch
from PIL import Image
from sklearn.metrics import accuracy_score, f1_score
from torch import nn
from torch.utils.data import DataLoader, Dataset
from torchvision import transforms
from torchvision.models import MobileNet_V3_Small_Weights, mobilenet_v3_small
from tqdm import tqdm

from ml.split_integrity import validate_split_integrity
from ml.training_metadata import build_run_metadata


MEAN = (0.485, 0.456, 0.406)
STD = (0.229, 0.224, 0.225)


class CropImageDataset(Dataset):
    def __init__(self, rows: list[dict[str, str]], dataset_root: Path, class_to_index: dict[str, int], training: bool):
        self.rows = rows
        self.dataset_root = dataset_root
        self.class_to_index = class_to_index
        size = 224
        if training:
            self.transform = transforms.Compose([
                transforms.Resize((size, size)),
                transforms.RandomHorizontalFlip(p=0.5),
                transforms.RandomRotation(degrees=10),
                transforms.ColorJitter(brightness=0.12, contrast=0.12, saturation=0.08),
                transforms.ToTensor(),
                transforms.Normalize(MEAN, STD),
            ])
        else:
            self.transform = transforms.Compose([
                transforms.Resize((size, size)),
                transforms.ToTensor(),
                transforms.Normalize(MEAN, STD),
            ])

    def __len__(self) -> int:
        return len(self.rows)

    def __getitem__(self, index: int):
        row = self.rows[index]
        path = (self.dataset_root / row["image_path"]).resolve()
        with Image.open(path) as source:
            image = source.convert("RGB")
        return self.transform(image), self.class_to_index[row["class_label"]]


def read_manifest(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    required = {"image_path", "class_label", "split", "group_id", "source_id", "license_id", "commercial_use_status"}
    if not rows or not required.issubset(rows[0]):
        raise ValueError("Use the normalized manifest created by prepare_manifest.py.")
    return rows


def seed_everything(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
    if hasattr(torch.backends, "cudnn"):
        torch.backends.cudnn.deterministic = True
        torch.backends.cudnn.benchmark = False


def seed_worker(worker_id: int) -> None:
    worker_seed = torch.initial_seed() % (2**32)
    np.random.seed(worker_seed)
    random.seed(worker_seed)


def build_model(num_classes: int, pretrained: bool = True) -> nn.Module:
    weights = MobileNet_V3_Small_Weights.DEFAULT if pretrained else None
    model = mobilenet_v3_small(weights=weights)
    input_features = model.classifier[-1].in_features
    model.classifier[-1] = nn.Linear(input_features, num_classes)
    return model


def evaluate(model, loader, device):
    model.eval()
    actual, predicted = [], []
    with torch.no_grad():
        for images, labels in loader:
            images = images.to(device)
            logits = model(images)
            predicted.extend(logits.argmax(dim=1).cpu().tolist())
            actual.extend(labels.tolist())
    return {
        "accuracy": float(accuracy_score(actual, predicted)),
        "macro_f1": float(f1_score(actual, predicted, average="macro", zero_division=0)),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Train the Smart Agriculture MobileNetV3 baseline.")
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--dataset-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path("ml/checkpoints/best_model.pt"))
    parser.add_argument("--epochs", type=int, default=25)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--learning-rate", type=float, default=3e-4)
    parser.add_argument("--patience", type=int, default=5)
    parser.add_argument("--num-workers", type=int, default=0)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--no-pretrained", action="store_true")
    parser.add_argument("--commercial-use", action="store_true", help="Reject dataset sources not cleared for commercial training.")
    args = parser.parse_args()

    if args.epochs < 1 or args.batch_size < 1:
        raise ValueError("Epochs and batch size must be positive.")

    seed_everything(args.seed)
    dataset_root = args.dataset_root.resolve()
    rows = read_manifest(args.manifest)
    validate_split_integrity(rows)
    if args.commercial_use:
        blocked = sorted({row["source_id"] for row in rows if row["commercial_use_status"] != "allowed_with_attribution"})
        if blocked:
            raise ValueError(f"These sources are not cleared for commercial training: {blocked}")
    train_rows = [row for row in rows if row["split"] == "train"]
    val_rows = [row for row in rows if row["split"] == "val"]
    test_rows = [row for row in rows if row["split"] == "test"]
    if not train_rows or not val_rows or not test_rows:
        raise ValueError("Manifest must contain non-empty train, val and test splits.")

    class_names = sorted({row["class_label"] for row in train_rows})
    class_to_index = {name: index for index, name in enumerate(class_names)}
    for row in val_rows + test_rows:
        if row["class_label"] not in class_to_index:
            raise ValueError(f"Class '{row['class_label']}' appears outside the training split.")

    train_counts = Counter(row["class_label"] for row in train_rows)
    class_weights = torch.tensor(
        [len(train_rows) / (len(class_names) * train_counts[name]) for name in class_names],
        dtype=torch.float32,
    )

    loader_generator = torch.Generator()
    loader_generator.manual_seed(args.seed)
    train_loader = DataLoader(
        CropImageDataset(train_rows, dataset_root, class_to_index, training=True),
        batch_size=args.batch_size,
        shuffle=True,
        num_workers=args.num_workers,
        generator=loader_generator,
        worker_init_fn=seed_worker,
    )
    val_loader = DataLoader(
        CropImageDataset(val_rows, dataset_root, class_to_index, training=False),
        batch_size=args.batch_size,
        shuffle=False,
        num_workers=args.num_workers,
    )
    test_loader = DataLoader(
        CropImageDataset(test_rows, dataset_root, class_to_index, training=False),
        batch_size=args.batch_size,
        shuffle=False,
        num_workers=args.num_workers,
    )

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    run_metadata = build_run_metadata(
        args.manifest,
        rows,
        class_names,
        seed=args.seed,
        epochs=args.epochs,
        batch_size=args.batch_size,
        learning_rate=args.learning_rate,
        patience=args.patience,
        pretrained=not args.no_pretrained,
        num_workers=args.num_workers,
        device=str(device),
        python_version=platform.python_version(),
        torch_version=str(torch.__version__),
    )
    model = build_model(len(class_names), pretrained=not args.no_pretrained).to(device)
    optimizer = torch.optim.AdamW(
        model.parameters(),
        lr=args.learning_rate,
        weight_decay=1e-4,
    )
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(
        optimizer, mode="max", factor=0.5, patience=2
    )
    loss_function = nn.CrossEntropyLoss(weight=class_weights.to(device))
    args.output.parent.mkdir(parents=True, exist_ok=True)

    best_f1 = -1.0
    epochs_without_improvement = 0
    history = []

    for epoch in range(1, args.epochs + 1):
        model.train()
        running_loss = 0.0
        progress = tqdm(train_loader, desc=f"Epoch {epoch}/{args.epochs}")
        for images, labels in progress:
            images, labels = images.to(device), labels.to(device)
            optimizer.zero_grad(set_to_none=True)
            logits = model(images)
            loss = loss_function(logits, labels)
            loss.backward()
            optimizer.step()
            running_loss += loss.item() * images.size(0)
            progress.set_postfix(loss=f"{loss.item():.4f}")

        train_loss = running_loss / len(train_loader.dataset)
        validation = evaluate(model, val_loader, device)
        scheduler.step(validation["macro_f1"])
        record = {
            "epoch": epoch,
            "train_loss": train_loss,
            "val_accuracy": validation["accuracy"],
            "val_macro_f1": validation["macro_f1"],
        }
        history.append(record)
        print(json.dumps(record))

        if validation["macro_f1"] > best_f1:
            best_f1 = validation["macro_f1"]
            epochs_without_improvement = 0
            torch.save({
                "model_architecture": "mobilenet_v3_small",
                "class_names": class_names,
                "input_size": 224,
                "mean": MEAN,
                "std": STD,
                "state_dict": model.state_dict(),
                "best_validation_macro_f1": best_f1,
                "epoch": epoch,
                "training_seed": args.seed,
                "run_metadata": run_metadata,
            }, args.output)
        else:
            epochs_without_improvement += 1
            if epochs_without_improvement >= args.patience:
                print("Early stopping: validation macro F1 did not improve.")
                break

    checkpoint = torch.load(args.output, map_location=device, weights_only=True)
    model.load_state_dict(checkpoint["state_dict"])
    test_metrics = evaluate(model, test_loader, device)
    summary = {
        "checkpoint": str(args.output),
        "classes": len(class_names),
        "train_images": len(train_rows),
        "validation_images": len(val_rows),
        "test_images": len(test_rows),
        "best_validation_macro_f1": best_f1,
        "test": test_metrics,
        "history": history,
        "run_metadata": checkpoint["run_metadata"],
        "note": "Research baseline only. Do not enable farmer-facing diagnosis until independent field evaluation, calibration, OOD testing and expert review are complete.",
    }
    metrics_path = args.output.with_suffix(".metrics.json")
    metrics_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
