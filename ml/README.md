# Crop disease model workspace

This folder contains the isolated research and training pipeline for crop image classification. It is separate from the FastAPI runtime so training dependencies do not make the web API large or difficult to deploy.

## Environment

Use Python 3.11 or 3.12 for the training environment.

```bash
python -m venv .venv-ml
# Windows PowerShell
.venv-ml\Scripts\Activate.ps1
# macOS / Linux
source .venv-ml/bin/activate

python -m pip install --upgrade pip
pip install -r ml/requirements.txt
```

## Dataset preparation

Do not commit downloaded image datasets or model weights to Git. Keep local copies under `ml/data/raw/`.

1. Review `ml/dataset_sources.csv` and the original source licence.
2. Prepare a CSV using `ml/manifest_template.csv`.
3. Each row must identify the image, crop, condition, source, original image ID, plant/capture group and split.
4. Keep every augmented version or repeated photo of the same plant in the same split.
5. Validate the manifest before training.

```bash
python -m ml.prepare_manifest --manifest ml/data/manifest.csv --dataset-root ml/data/raw --commercial-use --output ml/data/clean_manifest.csv
```

Remove `--commercial-use` only for a clearly non-commercial research run. The commercial flag rejects sources that are not cleared for commercial training. A dataset marked `legal_review_required` must not be used in a commercial model until the licence has been reviewed and recorded.

## Image quality and dataset-balance audit

Run this after creating the cleaned manifest and before training. It checks image dimensions, basic sharpness, brightness and contrast, then reports class/source counts by split.

```bash
python -m ml.audit_images --manifest ml/data/clean_manifest.csv --dataset-root ml/data/raw --output-csv ml/runs/image_quality_audit.csv --output-report ml/runs/dataset_audit.json
```

The default thresholds are screening values, not universal definitions of a usable field image. Tune them against representative images from the target farms. A flag is a prompt for human review, not an automatic reason to delete an image. Review flagged images and a sample of unflagged images; confirm labels and split balance before training. The report does not claim to detect every near-duplicate or establish field readiness.

## Near-duplicate screening

Run this after the image-quality audit and before training. It uses an average perceptual hash to identify visually similar image pairs, including simple resized copies, and highlights pairs split across train/validation/test.

```bash
python -m ml.audit_near_duplicates --manifest ml/data/clean_manifest.csv --dataset-root ml/data/raw --output-csv ml/runs/near_duplicate_candidates.csv --output-report ml/runs/near_duplicate_summary.json
```

The default Hamming-distance threshold is a conservative screening starting point, not a universal duplicate rule. The pairwise comparison is quadratic in the number of images, so run it on a curated dataset first. Candidate pairs must be reviewed manually; the tool never deletes files or changes splits. Resolve cross-split candidates by checking original plant/capture identity and grouping related images into one split.

## Crop-mismatch and unknown-image abstention evaluation

The evaluation harness consumes labelled model predictions for both supported/known crop-condition examples and unsupported or out-of-distribution (OOD) examples. Prepare a CSV with `true_label,predicted_label,confidence,is_ood`; use `is_ood=true` for unsupported crops or deliberately held-out unknown conditions.

```bash
python -m ml.evaluate_abstention --predictions ml/runs/ood_predictions.csv --output ml/runs/abstention_report.json
```

The report measures known-example coverage, accuracy among accepted known examples, and the rate at which OOD examples are incorrectly accepted at each confidence threshold. It does not calibrate confidence or choose a production threshold. Thresholds must be selected on a dedicated validation set and evaluated once on an independent test set. Do not treat a high softmax score as proof that an image belongs to a supported crop or disease.

## Train the baseline

```bash
python ml/train_classifier.py --manifest ml/data/clean_manifest.csv --dataset-root ml/data/raw --output ml/checkpoints/mobilenet_v3_small.pt --epochs 25 --commercial-use
```

The baseline uses MobileNetV3-Small at 224 × 224 pixels. Keep `--commercial-use` enabled for a model intended for a commercial product; it checks the licence status recorded in the cleaned manifest. It saves the best checkpoint based on validation macro F1 and reports test accuracy and macro F1.

## Evaluate and inspect a sample

```bash
python ml/evaluate_classifier.py --manifest ml/data/clean_manifest.csv --dataset-root ml/data/raw --checkpoint ml/checkpoints/mobilenet_v3_small.pt --split test --output ml/runs/evaluation

python ml/predict.py ^
  --image path/to/a/test-image.jpg ^
  --checkpoint ml/checkpoints/mobilenet_v3_small.pt
```

The prediction script is for model development only. Its softmax scores are not calibrated probabilities and must not be shown to farmers as a diagnosis.

## Important

A high random-split accuracy is not evidence that a model works in farmers' fields. Complete the independent field evaluation, calibration, crop-mismatch checks and out-of-distribution tests in [the AI disease model plan](../docs/AI_DISEASE_MODEL_PLAN.md) before connecting a model to the application. The production API intentionally continues to return `not_configured` until those gates are met.
