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

First, review `ml/dataset_sources.csv` and the original dataset licence. A registry entry is a research note, not a legal opinion or proof that a Kaggle mirror has the same rights as its upstream dataset.

Before choosing or downloading a source, read [the dataset selection and audit plan](../docs/ML_DATASET_SELECTION.md). A Digital Green snapshot has already been checked in a controlled validation run: 989 image files decoded, 872 image-level annotation records were accepted, and 117 were held for manual review. Keep that source reserved for independent field-style evaluation; do not use it in the first training run. The raw archive and audit reports are not committed to Git.

The official PlantDoc repository metadata audit is complete. Its current tree has 2,578 image files across 28 folders, 12 exact duplicate groups (11 crossing train/test), and 9 groups with conflicting folder labels. The README says images were scraped from the internet, so the repository CC BY 4.0 notice does not by itself clear underlying image rights. PlantDoc is on hold pending image-level cleanup, expert label review and rights review; see [the audit report](../docs/PLANTDOC_AUDIT.md).

Groundnut Koppal archive and workbook have now been inspected. All 10,361 JPEGs decode and folder counts match the published class totals, but training is on hold: the workbook has 147 repeated File IDs (143 with conflicting labels), one archive image lacks a metadata row, and it provides no original-photo family identifier. Exact-byte screening found 10 duplicate groups, eight with conflicting healthy/nutrition-deficiency folder labels. The supplied test split is not yet certified as leakage-resistant; near-duplicate screening, family mapping and expert label adjudication are still required. See [the updated Groundnut dataset audit](../docs/GROUNDNUT_DATASET_AUDIT.md).

### Prepare Digital Green expert annotations

Digital Green publishes one row per expert review, not one row per photograph. Group the CSV rows by `image_file` before using any labels. Download the dataset from the [official Hugging Face dataset page](https://huggingface.co/datasets/DigiGreen/Crop_Disease_Images) into a local folder, preserving its `images/` directory and `annotations.csv` file.

Run the image-level adapter:

```bash
python -m ml.prepare_digigreen_annotations --annotations ml/data/raw/digitalgreen/annotations.csv --dataset-root ml/data/raw/digitalgreen --accepted-output ml/data/processed/digitalgreen_accepted.csv --review-output ml/data/processed/digitalgreen_review.csv
```

The adapter:
- groups all expert reviews for one photograph into one record;
- accepts only unanimous crop and single-diagnosis labels;
- sends conflicting crop/diagnosis labels and multi-diagnosis records to a separate review queue;
- validates image paths and image decoding;
- deliberately ignores the source `details` field, which can contain treatment or pesticide advice;
- adds unique-image class support and a warning flag; classes below three photographs are not suitable for a three-way split, while classes with fewer than ten images need cautious metric interpretation;
- does not create train/validation/test splits or claim that a source image is a verified independent plant.

The accepted CSV is an image-level label inventory for manual audit and independent field evaluation. It is not directly a training manifest. Do not mix this field-evaluation source into training if it is being reserved as an independent evaluation set. Review the queue and source attribution before any further use.

### Convert a class-folder dataset

Create an explicit class mapping CSV. Folder names must match the dataset's class directories exactly; do not infer crop or disease labels from folder names.

Example `ml/data/class_mapping.csv`:

```csv
class_folder,crop,condition
Rice___Blast,Rice,Blast
Rice___Healthy,Rice,Healthy
```

For a dataset that already has official `train/`, `val/` and `test/` folders, preserve those splits:

```bash
python -m ml.ingest_dataset --dataset-root ml/data/raw/paddy --class-mapping ml/data/class_mapping.csv --source-id paddy_source_id --output ml/data/paddy_manifest.csv
```

The expected layout is `dataset-root/train/class-folder/image`, `dataset-root/val/class-folder/image` and `dataset-root/test/class-folder/image`. The tool accepts JPEG, PNG and WEBP images. Every encountered class folder must have an explicit mapping.

If the source has no official splits, you must explicitly request a deterministic, class-stratified split:

```bash
python -m ml.ingest_dataset --dataset-root ml/data/raw/paddy --class-mapping ml/data/class_mapping.csv --source-id paddy_source_id --create-splits --seed 42 --output ml/data/paddy_manifest.csv
```

For this option, each class needs at least three independent images or groups. If the dataset provides original plant/capture identifiers, prepare a group CSV with `image_path,group_id` (paths relative to the dataset root) and pass `--groups ml/data/groups.csv`. Related images are assigned to one split. The group file must cover every image and a group cannot span class folders in this initial converter.

Without original group identifiers, the tool creates singleton groups only to satisfy the manifest schema and prints a warning: the split is image-level, not plant-level. Related photos may therefore leak across splits. Do not train on that split until provenance and near-duplicates have been reviewed; prefer official source splits or verified group IDs.

The converter never changes original images, invents class mappings, or claims that an image path is a verified plant identity. It rejects mixed folder layouts, missing class mappings, unsafe paths, incomplete group maps and groups crossing official splits.

Then validate the generated manifest:

```bash
python -m ml.prepare_manifest --manifest ml/data/paddy_manifest.csv --dataset-root ml/data/raw/paddy --commercial-use --output ml/data/clean_manifest.csv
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
python -m ml.train_classifier --manifest ml/data/clean_manifest.csv --dataset-root ml/data/raw --output ml/checkpoints/mobilenet_v3_small.pt --epochs 25 --commercial-use
```

The baseline uses MobileNetV3-Small at 224 × 224 pixels. Keep `--commercial-use` enabled for a model intended for a commercial product; it checks the licence status recorded in the cleaned manifest. Before training, it independently checks that a source group and an exact image hash do not appear across different splits, so a modified or hand-edited manifest cannot silently bypass those leakage checks. It saves the best checkpoint based on validation macro F1 and reports test accuracy and macro F1. Training uses a seeded data-loader generator and worker seeding, and configures deterministic cuDNN behavior where available. Each checkpoint and metrics report also records the manifest SHA-256, class-to-index mapping, per-split class counts, source and licence IDs, training hyperparameters, and Python/PyTorch runtime versions. This makes runs easier to audit and compare; exact bitwise reproducibility across different hardware, drivers and library versions is not guaranteed.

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


### Check the local training machine

Before installing PyTorch or starting a training run, inspect the laptop environment:

```powershell
python ml/check_environment.py --data-dir D:\\SmartAgriculture_Data
```

For a machine-readable report:

```powershell
python ml/check_environment.py --data-dir D:\\SmartAgriculture_Data --json
```

The diagnostic reports the Python version, whether `nvidia-smi` is available, NVIDIA GPU and driver details when available, PyTorch/CUDA visibility, GPU VRAM, and free space at the requested data directory. It does not install packages, change drivers, create directories, or start training. If PyTorch is missing, use the environment results to select a compatible installation rather than installing an arbitrary CUDA build.
