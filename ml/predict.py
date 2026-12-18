from __future__ import annotations

import argparse
import json
from pathlib import Path

import torch
from PIL import Image
from torchvision import transforms
from torchvision.models import mobilenet_v3_small


def main() -> None:
    parser = argparse.ArgumentParser(description="Run a research-only prediction with a saved checkpoint.")
    parser.add_argument("--image", type=Path, required=True)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--top-k", type=int, default=5)
    args = parser.parse_args()

    if not args.image.is_file():
        raise FileNotFoundError(args.image)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    checkpoint = torch.load(args.checkpoint, map_location=device, weights_only=True)
    class_names = checkpoint["class_names"]
    model = mobilenet_v3_small(weights=None)
    model.classifier[-1] = torch.nn.Linear(
        model.classifier[-1].in_features, len(class_names)
    )
    model.load_state_dict(checkpoint["state_dict"])
    model.to(device).eval()

    mean = checkpoint.get("mean", (0.485, 0.456, 0.406))
    std = checkpoint.get("std", (0.229, 0.224, 0.225))
    transform = transforms.Compose([
        transforms.Resize((checkpoint.get("input_size", 224),) * 2),
        transforms.ToTensor(),
        transforms.Normalize(mean, std),
    ])
    with Image.open(args.image) as source:
        image = transform(source.convert("RGB")).unsqueeze(0).to(device)

    with torch.no_grad():
        probabilities = torch.softmax(model(image), dim=1)[0]
    count = min(max(args.top_k, 1), len(class_names))
    values, indices = torch.topk(probabilities, k=count)
    predictions = []
    for probability, index in zip(values.cpu().tolist(), indices.cpu().tolist()):
        label = class_names[index]
        crop, _, condition = label.partition("::")
        predictions.append({
            "crop": crop,
            "condition": condition,
            "score": round(float(probability), 6),
        })

    print(json.dumps({
        "predictions": predictions,
        "model_architecture": checkpoint["model_architecture"],
        "warning": "Research-only output. Scores are not calibrated probabilities and must not be shown to farmers as a diagnosis.",
    }, indent=2))


if __name__ == "__main__":
    main()
