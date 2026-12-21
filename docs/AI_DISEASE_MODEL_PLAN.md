# Crop disease AI: dataset and evaluation plan

## Current application behaviour

Crop issue reports can be submitted and shared with verified experts after explicit farmer consent. The application does not currently diagnose a disease. Its API keeps `ai_status=not_configured`, and no prediction or treatment recommendation is shown to a farmer.

The `ml/` directory contains a separate research pipeline for validating data, training a MobileNetV3-Small baseline, exporting per-class metrics and running local sample predictions. It is not connected to the production API.

## Dataset review

The initial review identified the following sources. Licence status is recorded in `ml/dataset_sources.csv`; the original source page and licence must be checked again before each new release.

| Dataset | Useful coverage | Licence and intended use |
|---|---|---|
| PlantVillage | 54,306 images, 14 crop species and 26 diseases; useful as a controlled-background baseline | CC BY-SA 3.0. Keep separate until share-alike implications for a commercial model are reviewed. |
| PlantDoc | Paper reports 2,598 images; current repository tree has 2,578 files in 28 folders, with exact duplicates crossing the supplied split and some conflicting labels | Repository states CC BY 4.0, but internet-scraped underlying image rights are unverified; quarantined pending rights and label review. Not a clean test set. |
| Digital Green Crop Disease Expert Annotations | 989 crop photographs and 1,026 annotations across 74 crop types and 145 diagnosis labels; includes Andhra Pradesh and Telangana examples | CC BY 4.0 with attribution. Use image, crop and diagnosis fields only; do not train on the free-text advisory field. |
| FC45DHLPD | 15 crops and 45 disease/healthy categories, including rice, chilli, groundnut and cotton | CC BY 4.0 is stated on the dataset page, but the dataset combines multiple sources. Verify provenance, underlying licences and duplicates before using it in a commercial model. |
| Groundnut field dataset | 10,361 images across six conditions, sourced from 3,059 original field images with cropping/augmentation; collected in Koppal, Karnataka | CC BY 4.0 with attribution. Keep augmented variants grouped with their original capture during splitting. |
| ICAR rice and maize image dataset | Real-field rice and maize images with expert annotation | ICAR Data Use Licence is non-commercial. Do not use it in a commercial product unless written permission or a different applicable licence is obtained. |
| Kaggle PlantVillage listing | Broad controlled-background plant disease baseline; overlaps the original PlantVillage source | Kaggle listing displays CC BY-NC-SA 4.0. Research-only unless separate commercial permission is obtained; deduplicate against other copies. |
| Kaggle Paddy Doctor competition | Rice disease classification | Data is subject to competition rules. Review permitted reuse before training or redistribution; not cleared for commercial use yet. |
| Kaggle Cotton Plant Disease listing | Potential cotton-specific examples | Licence and provenance not yet verified. Quarantined; do not train until the original dataset terms and contents are checked. |

### Recommended starting data

- Keep Digital Green as an independent field-style evaluation source. Audit Groundnut Koppal as the first crop-specific training candidate. Keep PlantDoc quarantined until duplicate, label and underlying image-rights reviews are complete.
- Use PlantVillage as a controlled baseline only after licence review for commercial use.
- Use FC45DHLPD only after checking its underlying dataset provenance and removing cross-source duplicates.
- Keep the ICAR dataset out of commercial training until written permission is obtained.
- Kaggle is an additional discovery and download source, not a licence guarantee. Record the exact Kaggle dataset slug, version, uploader, original source, licence text and access date in the manifest before use.
- The Kaggle PlantVillage copy is not a new independent dataset and must be deduplicated against the original PlantVillage source. Its Kaggle listing shows CC BY-NC-SA 4.0, so keep it out of commercial training unless separate permission is obtained.
- Keep Paddy Doctor competition data quarantined until its competition rules are reviewed for the intended research and product use. Do not assume a competition notebook's Apache licence applies to the input images.
- Keep the Kaggle cotton dataset quarantined until its dataset page, licence and original provenance are confirmed.
- Collect new consented field photos for crops and conditions that are missing or poorly represented, especially turmeric and locally important varieties.

A dataset's label on a mirror or re-upload is not a substitute for the original licence. Do not redistribute source images or trained weights until the data rights review is complete.

## Model approach

The first baseline is MobileNetV3-Small with a 224 × 224 input. It is a compact starting point for a future mobile-friendly workflow, not a final model choice. Compare it against MobileNetV3-Large and EfficientNet-B0 only after a clean dataset and repeatable evaluation set exist. Train reproducible experiments in a Kaggle GPU notebook where eligible data is available, then record the dataset versions, runtime, random seed, code commit, checkpoint hash and metrics. Compare models on the same frozen splits; do not compare scores from different test sets.

Each output class is represented as a crop and condition pair, for example `Rice::Blast` or `Groundnut::Early_leaf_spot`. Keep pests, nutrient deficiencies and diseases distinct in the label map. Do not merge visually similar conditions without expert agreement.

## Data integrity and split rules

- Store downloaded data under `ml/data/raw/`; do not commit it to Git.
- Record the dataset source, version, licence, attribution and original image ID for every image.
- Record a `group_id` for the same plant, leaf, field capture or original photo.
- Keep every crop, crop, crop/augmentation variant and near-duplicate from the same group in exactly one split.
- Detect exact duplicates by SHA-256 and review perceptual duplicates across datasets before training.
- Use train, validation and test splits. Never tune thresholds against the final test set.
- Keep an external dataset test separate from the training source. A model trained on PlantVillage must be evaluated on independent field-style data, not only a random PlantVillage split.

## Evaluation required before farmer-facing use

Report, at minimum:

- Per-class precision, recall and F1, macro F1 and balanced accuracy.
- Confusion matrix and class support; do not hide weak or unsupported classes behind overall accuracy.
- Calibration error and reliability plots before presenting any confidence score.
- Crop mismatch, poor-image and out-of-distribution performance.
- Selective prediction coverage versus error: the system should abstain when it is unsure.
- False confident diagnosis rate, especially for healthy plants, pests, nutrient deficiency and unsupported crops.
- Inference latency and memory use on the intended server and representative Android devices.
- Independent field performance across districts, seasons, varieties, lighting and phone cameras.

## Required abstention behaviour

The model must not return a disease diagnosis when:

- The selected crop and the visible plant appear inconsistent.
- The image is blurry, too dark, too distant, occluded or does not show a useful plant area.
- The crop or condition is outside the supported class list.
- The sample is out of distribution or model confidence is not calibrated above an expert-approved threshold.
- The image contains multiple plants or mixed symptoms that the model has not been validated to handle.

In these cases, ask for a clearer image or offer a verified expert consultation. Do not guess. Do not generate pesticide product or dosage instructions. Keep general crop-care information separate from model output.

## Release gates

1. Dataset licence and farmer-photo consent review completed.
2. Source-level and group-level split leakage checks pass.
3. Independent expert-labelled field test set is frozen.
4. Per-class performance and calibration meet thresholds agreed with agricultural experts.
5. Crop mismatch, image-quality and OOD abstention tests pass.
6. Model artefact is versioned with its training data manifest, code commit, metrics and licence records.
7. The API can disable or roll back a model version without affecting report submission or expert consultation.
8. Farmer-facing wording is reviewed by agricultural experts and translated into Telugu, Hindi and English.

Until every gate is reviewed, leave the application in `not_configured` mode and route farmers to the existing expert workflow.
